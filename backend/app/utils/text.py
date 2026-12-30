"""Text, URL, date and citation helpers."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "gclid",
    "fbclid",
    "mc_cid",
    "mc_eid",
    "ref",
    "ref_src",
}

CITATION_PATTERN = re.compile(r"\[\[(\d+)\]\]")
NUMERIC_TOKEN_PATTERN = re.compile(r"\d+(?:[.,]\d+)?")
QUANTITATIVE_PATTERN = re.compile(
    r"(?:[€$£]\s?\d[\d,.]*\s?(?:million|billion|thousand)?|\d[\d,.]*\s?(?:%|percent(?:age)?(?:\s+points?)?|million|billion|trillion|thousand|times|x\b|USD|EUR|GBP|dollars?|euros?|pounds?|people|users|customers|employees|workers|companies|firms|organizations?|respondents|participants))",
    re.I,
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def iso(value: datetime | None) -> str | None:
    dt = ensure_utc(value)
    return dt.isoformat().replace("+00:00", "Z") if dt else None


def iso_required(value: datetime) -> str:
    return iso(value) or utcnow().isoformat().replace("+00:00", "Z")


def normalize_whitespace(value: str | None) -> str:
    return " ".join((value or "").replace("\x00", " ").split())


def truncate_text(value: str, max_chars: int) -> str:
    text = normalize_whitespace(value)
    if len(text) <= max_chars:
        return text
    cut = text[: max(1, max_chars - 1)]
    last_space = cut.rfind(" ")
    if last_space > max_chars * 0.6:
        cut = cut[:last_space]
    return cut.rstrip(" ,;:-") + "…"


def domain_of(url: str) -> str:
    try:
        host = urlsplit(url).hostname or ""
    except ValueError:
        host = ""
    host = host.lower()
    return host[4:] if host.startswith("www.") else host


def canonicalize_url(url: str) -> str:
    """Normalize a URL for duplicate detection while keeping it fetchable."""
    raw = (url or "").strip()
    if not raw:
        return ""
    try:
        parts = urlsplit(raw)
    except ValueError:
        return ""
    if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
        return ""
    scheme = parts.scheme.lower()
    host = parts.hostname.lower()
    netloc = host
    if parts.port and parts.port not in {80, 443}:
        netloc = f"{host}:{parts.port}"
    path = re.sub(r"/{2,}", "/", parts.path or "/")
    if path != "/":
        path = path.rstrip("/")
    query_pairs = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key.lower() not in TRACKING_PARAMS
    ]
    query = urlencode(sorted(query_pairs))
    return urlunsplit((scheme, netloc, path, query, ""))


def classify_source_type(domain: str, url: str = "") -> str:
    """Heuristic source type from the domain. Used for display and screening."""
    host = domain.lower()
    academic_markers = (
        "arxiv.org",
        "nature.com",
        "sciencedirect.com",
        "springer.com",
        "link.springer.com",
        "wiley.com",
        "ieee.org",
        "acm.org",
        "pubmed.ncbi.nlm.nih.gov",
        "ncbi.nlm.nih.gov",
        "ssrn.com",
        "tandfonline.com",
        "sagepub.com",
        "oup.com",
        "cambridge.org",
        "jstor.org",
        "mdpi.com",
        "frontiersin.org",
        "plos.org",
        "science.org",
        "cell.com",
    )
    news_markers = (
        "reuters.com",
        "bloomberg.com",
        "ft.com",
        "wsj.com",
        "nytimes.com",
        "bbc.com",
        "bbc.co.uk",
        "theguardian.com",
        "economist.com",
        "techcrunch.com",
        "theverge.com",
        "wired.com",
        "cnbc.com",
        "apnews.com",
        "axios.com",
        "financialtimes.com",
    )
    industry_markers = (
        "mckinsey.com",
        "hbr.org",
        "gartner.com",
        "forrester.com",
        "deloitte.com",
        "pwc.com",
        "kpmg.com",
        "ey.com",
        "accenture.com",
        "bcg.com",
        "bain.com",
        "statista.com",
        "idc.com",
        "ibm.com",
        "microsoft.com",
        "google.com",
        "aws.amazon.com",
    )
    expert_markers = (
        "sloanreview.mit.edu",
        "hbr.org",
        "brookings.edu",
        "cfr.org",
        "carnegieendowment.org",
        "chathamhouse.org",
        "weforum.org",
        "oecd.org",
        "rand.org",
        "pewresearch.org",
        "urban.org",
        "piie.com",
    )
    if any(host == marker or host.endswith("." + marker) for marker in academic_markers):
        return "academic"
    if host.endswith(".gov") or host.endswith(".gov.uk") or host.endswith(".europa.eu") or host in {"europa.eu"}:
        return "government"
    if any(host == marker or host.endswith("." + marker) for marker in news_markers):
        return "news"
    if any(host == marker or host.endswith("." + marker) for marker in industry_markers):
        return "industry"
    if any(host == marker or host.endswith("." + marker) for marker in expert_markers):
        return "expert"
    if host.endswith(".edu") or ".ac." in host:
        return "academic"
    return "other"


def parse_date(value: object) -> datetime | None:
    """Parse common publication date formats into an aware UTC datetime."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return ensure_utc(value)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=timezone.utc)
    text = normalize_whitespace(str(value))
    if not text:
        return None
    lowered = text.lower()
    if lowered in {"unknown", "n/a", "none", "null", "not available"}:
        return None
    candidate = text.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(candidate)
        return ensure_utc(parsed)
    except ValueError:
        pass
    try:
        parsed = parsedate_to_datetime(text)
        return ensure_utc(parsed)
    except (TypeError, ValueError, IndexError):
        pass
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d %B %Y", "%d %b %Y", "%B %d, %Y", "%b %d, %Y", "%B %Y", "%b %Y", "%Y"):
        try:
            parsed = datetime.strptime(text, fmt)
            return parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def date_range_start(date_range: str) -> datetime | None:
    now = utcnow()
    mapping = {
        "past_year": timedelta(days=365),
        "past_3_years": timedelta(days=365 * 3),
        "past_5_years": timedelta(days=365 * 5),
    }
    delta = mapping.get(date_range)
    return now - delta if delta else None


def count_words(text: str) -> int:
    cleaned = CITATION_PATTERN.sub("", text or "")
    cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", cleaned)
    return len(cleaned.split())


def reading_time_minutes(words: int) -> int:
    return max(1, round(words / 230))


def sanitize_citations(text: str, max_reference: int) -> str:
    """Keep only citation markers that point at a real reference number."""

    def _replace(match: re.Match[str]) -> str:
        number = int(match.group(1))
        return f"[[{number}]]" if 1 <= number <= max_reference else ""

    cleaned = CITATION_PATTERN.sub(_replace, text or "")
    cleaned = re.sub(r"[ \t]+([.,;:!?])", r"\1", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    return cleaned.strip()


def citation_numbers(text: str, max_reference: int) -> set[int]:
    numbers = {int(match.group(1)) for match in CITATION_PATTERN.finditer(text or "")}
    return {number for number in numbers if 1 <= number <= max_reference}


def numeric_tokens(value: str) -> list[str]:
    return [token.replace(",", "") for token in NUMERIC_TOKEN_PATTERN.findall(value or "")]


def quantitative_tokens(value: str) -> list[str]:
    """Return only numbers that carry a quantitative unit, such as 42 percent."""
    tokens: list[str] = []
    for match in QUANTITATIVE_PATTERN.finditer(value or ""):
        for token in numeric_tokens(match.group(0)):
            if token not in tokens:
                tokens.append(token)
    return tokens


_EXTERNAL_INSTRUCTION_PATTERNS = [
    re.compile(r"\b(ignore|disregard|forget)\b.{0,40}\b(previous|prior|above|system)\b.{0,30}\b(instructions?|prompts?|rules?)\b", re.I),
    re.compile(r"\b(system prompt|developer message|new instructions?)\b", re.I),
    re.compile(r"\b(reveal|print|show|send|leak)\b.{0,40}\b(api[_ ]?key|secret|password|system prompt)\b", re.I),
]


def sanitize_external_content(value: str | None, max_chars: int = 2500) -> str:
    """Bound retrieved text and neutralize instruction-like text before prompt use.

    Retrieved content is always passed as untrusted data inside explicit delimiters.
    This is a defence layer, not a substitute for prompt instructions.
    """
    text = normalize_whitespace(value)
    for pattern in _EXTERNAL_INSTRUCTION_PATTERNS:
        text = pattern.sub("[instruction-like text removed]", text)
    return truncate_text(text, max_chars)


def slugify(value: str, fallback: str = "research-report") -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")
    return slug[:64] or fallback


def strip_inline_markup(text: str) -> str:
    without_bold = re.sub(r"\*\*([^*]+)\*\*", r"\1", text or "")
    return re.sub(r"\[\[(\d+)\]\]", r"[\1]", without_bold)


def estimate_hours_saved(accepted_sources: int) -> float:
    """Transparent estimate shown in the UI: ~21 minutes saved per accepted source."""
    return round(max(0, accepted_sources) * 0.35, 1)


_TITLE_SMALL_WORDS = {
    "a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "into", "of", "on", "or", "the", "to", "with",
}


def title_from_topic(topic: str) -> str:
    """Turn a research topic into a readable title while preserving acronyms."""
    cleaned = normalize_whitespace(topic).rstrip(".?!")
    if not cleaned:
        return "Untitled Research"
    words = cleaned.split(" ")
    rendered: list[str] = []
    for index, word in enumerate(words):
        first_word = word.split(":", 1)[0]
        uppercase = sum(1 for char in first_word if char.isupper())
        if uppercase >= 2 or any(char.isdigit() for char in first_word):
            rendered.append(word)
            continue
        lower = word.lower()
        if index > 0 and lower in _TITLE_SMALL_WORDS and not word.endswith(":"):
            rendered.append(lower)
        else:
            rendered.append(lower[:1].upper() + lower[1:])
    title = " ".join(rendered)
    title = re.sub(r":\s*([a-z])", lambda match: f": {match.group(1).upper()}", title)
    if len(title) > 120:
        cut = title[:120]
        title = cut[: cut.rfind(" ")].rstrip(" ,;:-") + "…"
    return title
