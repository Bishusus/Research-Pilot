"""Webpage download and readable-text extraction using HTTPX and BeautifulSoup."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime

import httpx
from bs4 import BeautifulSoup, Comment

from app.core.config import Settings
from app.utils.text import normalize_whitespace, parse_date, truncate_text

logger = logging.getLogger(__name__)

STRIP_TAGS = ("script", "style", "noscript", "nav", "footer", "header", "aside", "form", "svg", "iframe", "button")
ALLOWED_CONTENT_TYPES = ("text/html", "application/xhtml+xml", "text/plain")
BROWSER_WALL_MARKERS = (
    "checking your browser",
    "verify you are human",
    "just a moment...",
    "attention required",
    "access denied",
    "enable javascript",
    "please enable cookies",
    "robot check",
    "captcha",
)


def is_browser_wall(title: str | None, text: str | None) -> bool:
    """Detect anti-bot, login or CAPTCHA pages that are not readable source content."""
    sample = f"{title or ''} {(text or '')[:800]}".lower()
    return any(marker in sample for marker in BROWSER_WALL_MARKERS)


@dataclass
class ExtractedPage:
    url: str
    title: str | None = None
    text: str = ""
    author: str | None = None
    published_date: datetime | None = None
    site_name: str | None = None
    ok: bool = False
    error: str | None = None


def _meta_content(soup: BeautifulSoup, *, names: tuple[str, ...] = (), properties: tuple[str, ...] = ()) -> str | None:
    for name in names:
        tag = soup.find("meta", attrs={"name": re.compile(rf"^{re.escape(name)}$", re.I)})
        if tag and tag.get("content"):
            return normalize_whitespace(str(tag.get("content")))
    for prop in properties:
        tag = soup.find("meta", attrs={"property": re.compile(rf"^{re.escape(prop)}$", re.I)})
        if tag and tag.get("content"):
            return normalize_whitespace(str(tag.get("content")))
    return None


def _json_ld_value(soup: BeautifulSoup, keys: tuple[str, ...]) -> str | None:
    for script in soup.find_all("script", attrs={"type": re.compile(r"application/ld\+json", re.I)}):
        raw = script.string or script.get_text() or ""
        if not raw.strip():
            continue
        try:
            data = json.loads(raw)
        except (ValueError, TypeError):
            continue
        stack = [data]
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack.extend(node)
                continue
            if not isinstance(node, dict):
                continue
            for key in keys:
                value = node.get(key)
                if isinstance(value, str) and value.strip():
                    return normalize_whitespace(value)
            graph = node.get("@graph")
            if isinstance(graph, list):
                stack.extend(graph)
    return None


def extract_readable_text(html: str, *, max_chars: int) -> dict[str, object]:
    """Parse HTML and return readable text plus metadata. Pure function for tests."""
    soup = BeautifulSoup(html, "html.parser")
    title = (
        _meta_content(soup, properties=("og:title", "twitter:title"))
        or (normalize_whitespace(soup.title.get_text()) if soup.title and soup.title.get_text() else None)
    )
    author = _meta_content(soup, names=("author", "article:author", "parsely-author", "byl"))
    published_raw = (
        _meta_content(
            soup,
            names=("article:published_time", "pubdate", "publishdate", "date", "dc.date", "dc.date.issued"),
            properties=("article:published_time", "og:published_time", "datePublished"),
        )
        or _json_ld_value(soup, ("datePublished", "dateCreated"))
    )
    site_name = _meta_content(soup, properties=("og:site_name",)) or _json_ld_value(soup, ("publisher",))
    if isinstance(site_name, str) and len(site_name) > 120:
        site_name = None

    for tag in soup(STRIP_TAGS):
        tag.decompose()
    for comment in soup.find_all(string=lambda value: isinstance(value, Comment)):
        comment.extract()

    root = soup.find("article") or soup.find("main") or soup.body or soup
    lines: list[str] = []
    seen: set[str] = set()
    for element in root.find_all(["h1", "h2", "h3", "h4", "p", "li", "blockquote"]):
        text = normalize_whitespace(element.get_text(" ", strip=True))
        if len(text) < 35:
            continue
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        lines.append(text)
    if not lines:
        text = normalize_whitespace(root.get_text(" ", strip=True))
        if text:
            lines = [text]

    joined = "\n\n".join(lines)
    return {
        "title": title,
        "author": author[:200] if author else None,
        "published_date": parse_date(published_raw),
        "site_name": site_name,
        "text": truncate_text(joined, max_chars),
    }


class WebScraper:
    """Fetches a page and extracts its main readable text.

    Extraction failures are reported in the result; the researcher agent then
    falls back to the search-provided snippet and records that limitation.
    """

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self.settings = settings
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            follow_redirects=True,
            timeout=httpx.Timeout(settings.scrape_timeout_seconds, connect=6.0),
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 ResearchPilot/1.0"
                ),
                "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
                "Accept-Language": "en-US,en;q=0.8",
            },
        )

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def fetch(self, url: str) -> ExtractedPage:
        try:
            async with self._client.stream("GET", url) as response:
                if response.status_code >= 400:
                    return ExtractedPage(url=url, ok=False, error=f"HTTP {response.status_code}")
                content_type = (response.headers.get("content-type") or "").lower()
                if content_type and not any(allowed in content_type for allowed in ALLOWED_CONTENT_TYPES):
                    return ExtractedPage(url=url, ok=False, error=f"Unsupported content type: {content_type.split(';')[0]}")
                chunks: list[bytes] = []
                size = 0
                max_bytes = 2_500_000
                async for chunk in response.aiter_bytes():
                    chunks.append(chunk)
                    size += len(chunk)
                    if size >= max_bytes:
                        break
            raw = b"".join(chunks)
            encoding = response.encoding or "utf-8"
            html = raw.decode(encoding, errors="replace")
            if "text/plain" in content_type:
                text = truncate_text(html, self.settings.scrape_max_content_chars)
                return ExtractedPage(url=str(response.url), text=text, ok=bool(text))
            parsed = extract_readable_text(html, max_chars=self.settings.scrape_max_content_chars)
            text = str(parsed["text"] or "")
            page_title = parsed["title"] if isinstance(parsed["title"], str) else None
            if is_browser_wall(page_title, text):
                return ExtractedPage(
                    url=str(response.url),
                    title=page_title,
                    ok=False,
                    error="Page appeared to be a browser check or access wall",
                )
            return ExtractedPage(
                url=str(response.url),
                title=page_title,
                author=parsed["author"] if isinstance(parsed["author"], str) else None,
                published_date=parsed["published_date"] if isinstance(parsed["published_date"], datetime) else None,
                site_name=parsed["site_name"] if isinstance(parsed["site_name"], str) else None,
                text=text,
                ok=len(text) >= 120,
                error=None if len(text) >= 120 else "Page contained little readable text",
            )
        except httpx.TimeoutException:
            return ExtractedPage(url=url, ok=False, error="Request timed out")
        except httpx.HTTPError as exc:
            return ExtractedPage(url=url, ok=False, error=f"HTTP error: {exc.__class__.__name__}")
        except Exception as exc:  # noqa: BLE001 - extraction must never crash the workflow
            logger.debug("Scrape failed for %s: %s", url, exc)
            return ExtractedPage(url=url, ok=False, error="Extraction failed")
