"""Tavily web search client built on HTTPX with retries."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import httpx

from app.core.config import Settings
from app.core.errors import SearchError, SearchNotConfiguredError
from app.utils.retry import retry_async
from app.utils.text import date_range_start, parse_date

logger = logging.getLogger(__name__)

RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}


@dataclass
class SearchResult:
    title: str
    url: str
    content: str
    score: float
    published_date: datetime | None
    raw_content: str | None = None


def _retryable(exc: Exception) -> bool:
    if isinstance(exc, (httpx.TimeoutException, httpx.TransportError)):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in RETRYABLE_STATUS
    return False


class TavilySearchClient:
    """Thin async wrapper around POST https://api.tavily.com/search."""

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self.settings = settings
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            timeout=httpx.Timeout(settings.tavily_timeout_seconds, connect=10.0),
            headers={"User-Agent": "ResearchPilot/1.0"},
        )

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def search(
        self,
        query: str,
        *,
        max_results: int | None = None,
        date_range: str = "any",
    ) -> list[SearchResult]:
        if not self.settings.tavily_key:
            raise SearchNotConfiguredError(
                "Web search is not configured. Set TAVILY_API_KEY on the backend and restart it."
            )
        clean_query = " ".join(query.split())[:400]
        if not clean_query:
            return []
        limit = max(1, min(20, max_results or self.settings.search_max_results_per_query))
        payload: dict[str, Any] = {
            "query": clean_query,
            "search_depth": self.settings.tavily_search_depth,
            "max_results": limit,
            "topic": "general",
            "include_answer": False,
            "include_raw_content": False,
            "include_published_date": True,
        }
        start = date_range_start(date_range)
        if start is not None:
            payload["start_date"] = start.strftime("%Y-%m-%d")

        url = f"{self.settings.tavily_base_url.rstrip('/')}/search"
        headers = {
            "Authorization": f"Bearer {self.settings.tavily_key}",
            "Content-Type": "application/json",
        }
        attempts = max(1, self.settings.http_max_retries + 1)

        async def _request() -> dict[str, Any]:
            response = await self._client.post(url, json=payload, headers=headers)
            if response.status_code in {401, 403}:
                raise SearchError(
                    "Tavily rejected the API key. Check TAVILY_API_KEY on the backend.",
                    status_code=502,
                )
            if response.status_code in RETRYABLE_STATUS:
                raise httpx.HTTPStatusError(
                    f"Tavily returned HTTP {response.status_code}",
                    request=response.request,
                    response=response,
                )
            if response.status_code >= 400:
                raise SearchError(
                    f"Tavily search failed with HTTP {response.status_code}: {response.text[:240]}"
                )
            try:
                data = response.json()
            except ValueError as exc:
                raise SearchError("Tavily returned a response that was not valid JSON.") from exc
            if not isinstance(data, dict):
                raise SearchError("Tavily returned an unexpected response format.")
            return data

        try:
            data = await retry_async(
                _request,
                attempts=attempts,
                base_delay=self.settings.retry_base_delay_seconds,
                retry_if=_retryable,
                on_retry=lambda attempt, exc, delay: logger.warning(
                    "Tavily search failed (attempt %s/%s), retrying in %.1fs: %s",
                    attempt,
                    attempts,
                    delay,
                    exc,
                ),
            )
        except SearchError:
            raise
        except Exception as exc:  # noqa: BLE001 - translated to a domain error
            logger.error("Tavily search failed after retries: %s", exc)
            raise SearchError(f"Web search failed after {attempts} attempts: {exc}") from exc

        raw_results = data.get("results")
        if not isinstance(raw_results, list):
            return []
        results: list[SearchResult] = []
        for item in raw_results:
            if not isinstance(item, dict):
                continue
            result_url = str(item.get("url") or "").strip()
            if not result_url:
                continue
            score_value = item.get("score")
            try:
                score = float(score_value) if score_value is not None else 0.0
            except (TypeError, ValueError):
                score = 0.0
            published = parse_date(
                item.get("published_date") or item.get("publishedDate") or item.get("date")
            )
            results.append(
                SearchResult(
                    title=" ".join(str(item.get("title") or result_url).split()),
                    url=result_url,
                    content=" ".join(str(item.get("content") or "").split()),
                    score=score,
                    published_date=published,
                    raw_content=item.get("raw_content") if isinstance(item.get("raw_content"), str) else None,
                )
            )
        return results[:limit]
