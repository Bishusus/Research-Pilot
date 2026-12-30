"""Source verification: accessibility, content and genuine metadata checks.

Verification only records what could actually be established from the fetched
page and search metadata. Missing fields stay unavailable; nothing is invented.
"""

from __future__ import annotations

import re
from typing import Any

from app.schemas.evidence import SourceVerificationSchema
from app.utils.text import canonicalize_url, classify_source_type, domain_of, iso, parse_date

PROMPT_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ignore_instructions", re.compile(r"\b(ignore|disregard|forget)\b.{0,40}\b(previous|prior|above|system)\b.{0,30}\b(instructions?|prompts?|rules?)\b", re.I)),
    ("role_override", re.compile(r"\b(you are now|act as|system prompt|developer message|new instructions?)\b", re.I)),
    ("exfiltrate_secrets", re.compile(r"\b(reveal|print|show|send|leak)\b.{0,40}\b(api[_ ]?key|secret|password|system prompt|instructions?)\b", re.I)),
    ("tool_override", re.compile(r"\b(call|invoke|execute)\b.{0,30}\b(tool|function|command|shell)\b", re.I)),
]

CHALLENGE_PATTERN = re.compile(
    r"(?:client challenge|checking your browser|verify (?:that )?you are human|verify you are human|"
    r"enable javascript and cookies|just a moment\.\.\.|access denied|attention required|captcha|"
    r"required part of this site couldn[’']?t load|browser (?:check|is not supported)|403 forbidden|"
    r"request blocked|page (?:could not be )?found|404 not found)",
    re.I,
)


def is_unusable_page(title: str | None, text: str | None) -> bool:
    """Detect browser challenge pages, access walls and error pages that are not article content."""
    head = f"{title or ''} {(text or '')[:600]}"
    return bool(CHALLENGE_PATTERN.search(head))


STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "about", "what", "which", "how", "are",
    "was", "were", "will", "can", "could", "should", "would", "their", "there", "have", "has", "been",
    "being", "between", "among", "than", "then", "also", "more", "most", "less", "over", "under", "does",
    "not", "but", "its", "our", "your", "you", "they", "them", "these", "those", "may", "might", "must",
    "when", "where", "why", "who", "a", "an", "of", "to", "in", "on", "by", "or", "as", "at", "is", "be",
    "it", "if", "we", "us", "i", "research", "question", "answer", "evidence", "source",
}


def detect_prompt_injection(text: str) -> list[str]:
    """Flag instruction-like text in retrieved content. Content is still material, never commands."""
    flags: list[str] = []
    sample = (text or "")[:20000]
    for name, pattern in PROMPT_INJECTION_PATTERNS:
        if pattern.search(sample):
            flags.append(name)
    return flags


def _terms(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z][a-z0-9\-]{2,}", (text or "").lower()) if token not in STOPWORDS}


def verify_source(
    source: dict[str, Any],
    *,
    question_text: str | None,
    topic_text: str,
    min_content_chars: int = 120,
) -> SourceVerificationSchema:
    """Verify one collected source from stored page metadata and text.

    ``accessible`` requires a successful page fetch. Search-result-only sources
    are marked partially verified and cannot support findings as full text.
    """
    url = str(source.get("url") or "")
    canonical = canonicalize_url(url)
    metadata = dict(source.get("source_metadata") or {})
    extracted = str(source.get("extracted_content") or "").strip()
    snippet = str(source.get("snippet") or "").strip()
    extraction_status = str(metadata.get("extraction_status") or "unknown")
    scrape_error = metadata.get("scrape_error")

    notes: list[str] = []
    accessible = bool(canonical) and extraction_status == "scraped"
    if not canonical:
        notes.append("URL is missing or invalid.")
    if not accessible:
        notes.append(f"Page could not be fully read ({scrape_error or extraction_status}).")

    blocked_page = is_unusable_page(
        str(source.get("title") or metadata.get("page_title") or ""),
        extracted or snippet,
    )
    if blocked_page:
        accessible = False
        notes.append("Page returned a browser challenge, access wall or error page; readable article content was not available.")
    content_available = accessible and len(extracted) >= min_content_chars
    if accessible and not content_available:
        notes.append(f"Page contained less than {min_content_chars} characters of readable text.")

    # Only metadata actually extracted from the fetched page is treated as verified.
    verified_title = str(metadata.get("page_title") or "").strip() or None
    verified_author = str(metadata.get("page_author") or "").strip()[:200] or None
    verified_publisher = str(metadata.get("page_site_name") or "").strip()[:200] or None
    verified_published = parse_date(metadata.get("page_published_date"))
    if verified_published is None and accessible:
        verified_published = parse_date(source.get("published_date"))
    if verified_title is None:
        notes.append("Article title could not be verified from the page; unavailable.")
    if verified_author is None:
        notes.append("Author or publishing organization could not be verified from the page; unavailable.")
    if verified_published is None:
        notes.append("Publication date could not be verified; unavailable.")

    domain = str(source.get("domain") or domain_of(canonical) or "unknown")
    inferred_category = classify_source_type(domain)
    declared_category = str(source.get("source_type") or "other")
    source_category = inferred_category if inferred_category != "other" else declared_category

    question_terms = _terms(f"{question_text or ''} {topic_text}")
    content_terms = _terms(f"{source.get('title') or ''} {snippet} {extracted}")
    overlap = len(question_terms & content_terms) / max(1, len(question_terms)) if question_terms else 0.0
    relevant = overlap >= 0.12 or (len(question_terms & content_terms) >= 2)
    supports = bool(content_available and (relevant or len(extracted) >= 400))

    flags = detect_prompt_injection(f"{source.get('title') or ''}\n{snippet}\n{extracted}")
    if flags:
        notes.append("Retrieved text contains instruction-like patterns; it was handled only as untrusted research material.")

    if accessible and content_available:
        status = "verified"
    elif (accessible or bool(snippet) or bool(canonical)) and not blocked_page:
        status = "partially_verified"
    elif blocked_page and bool(canonical):
        status = "partially_verified"
    else:
        status = "unverified"

    return SourceVerificationSchema(
        status=status,
        accessible=accessible,
        content_available=content_available,
        final_url=str(metadata.get("final_url") or canonical or url) or None,
        verified_title=verified_title,
        verified_author=verified_author,
        verified_publisher=verified_publisher,
        verified_published_at=iso(verified_published),
        source_category=source_category,
        relevant_to_question=bool(relevant),
        supports_research=bool(supports),
        extraction_status=extraction_status,
        prompt_injection_flags=flags,
        notes=list(dict.fromkeys(notes)),
    )


__all__ = ["detect_prompt_injection", "verify_source"]
