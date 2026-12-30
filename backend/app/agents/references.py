"""Reference lifecycle helpers: duplicate keys, citation pruning and summary counts.

A source moves through discovery, verification, acceptance, evidence extraction,
use in findings and citation in the final report. These steps are separate and
must not be treated as the same thing.
"""

from __future__ import annotations

import re
from typing import Any

from app.schemas.report import ReportDraft
from app.utils.text import CITATION_PATTERN, canonicalize_url, domain_of

DOI_PATTERN = re.compile(r"10\.\d{4,9}/[^\s\"<>?#]+", re.I)

SECTION_ATTRIBUTES = (
    "executive_summary",
    "introduction",
    "research_objectives",
    "methodology",
    "findings",
    "analysis",
    "discussion",
    "limitations",
    "conclusion",
    "recommendations",
    "future_research",
)


def extract_doi(url_or_text: str) -> str | None:
    """Return a normalized DOI when the URL or text contains one."""
    match = DOI_PATTERN.search(url_or_text or "")
    if not match:
        return None
    return match.group(0).rstrip(".,;)" ).lower()


def normalize_title(title: str) -> str:
    """Normalize a full title for exact-match duplicate detection."""
    return " ".join(re.findall(r"[a-z0-9]+", (title or "").lower()))


def duplicate_keys(source: dict[str, Any]) -> list[tuple[str, str]]:
    """Return strong identifiers for duplicate detection.

    The title key uses the full normalized title and a minimum length so two
    different articles with similar short titles are not merged.
    """
    keys: list[tuple[str, str]] = []
    source_id = str(source.get("id") or "").strip()
    if source_id:
        keys.append(("id", source_id))
    url = str(source.get("url") or "").strip()
    canonical = canonicalize_url(url)
    if canonical:
        keys.append(("url", canonical.lower()))
    doi = extract_doi(url) or extract_doi(str(source.get("doi") or ""))
    if doi:
        keys.append(("doi", doi))
    title = normalize_title(str(source.get("title") or ""))
    if len(title) >= 25 and len(title.split()) >= 4:
        keys.append(("title", title))
    return keys


def find_duplicate_sources(sources: list[dict[str, Any]]) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Group duplicate sources by canonical URL, DOI or full normalized title.

    Returns ``(duplicates, groups)`` where ``duplicates`` maps duplicate id to the
    kept source id and ``groups`` lists the duplicate relationships with reason.
    """
    seen: dict[tuple[str, str], str] = {}
    duplicates: dict[str, str] = {}
    groups: list[dict[str, Any]] = []
    for source in sources:
        source_id = str(source.get("id") or "")
        if not source_id:
            continue
        matched_kept: str | None = None
        matched_reason: str | None = None
        for kind, value in duplicate_keys(source):
            key = (kind, value)
            kept = seen.get(key)
            if kept and kept != source_id:
                matched_kept = kept
                matched_reason = kind
                break
        if matched_kept:
            duplicates[source_id] = matched_kept
            groups.append(
                {
                    "duplicateId": source_id,
                    "duplicateTitle": str(source.get("title") or ""),
                    "keptId": matched_kept,
                    "matchedBy": matched_reason,
                }
            )
            continue
        for key in duplicate_keys(source):
            seen.setdefault(key, source_id)
    return duplicates, groups


def _section_texts(draft: ReportDraft) -> list[tuple[Any, str, int]]:
    refs: list[tuple[Any, str, int]] = []
    for attribute in SECTION_ATTRIBUTES:
        section = getattr(draft, attribute)
        for index, value in enumerate(section.paragraphs):
            refs.append((section.paragraphs, value, index))
        if section.bullets:
            for index, value in enumerate(section.bullets):
                refs.append((section.bullets, value, index))
    return refs


def prune_unused_references(
    draft: ReportDraft,
    references: list[dict[str, Any]],
) -> tuple[ReportDraft, list[dict[str, Any]], list[dict[str, Any]], dict[int, int]]:
    """Keep only cited references and renumber citations consistently.

    Returns the updated draft, kept references (renumbered 1..N), unused
    references and the old-to-new number mapping. Citation markers that do not
    match any reference are left for the normal citation validator to remove.
    """
    reference_by_number: dict[int, dict[str, Any]] = {}
    for index, reference in enumerate(references, start=1):
        number = int(reference.get("number") or index)
        reference_by_number[number] = reference

    cited: set[int] = set()
    for _container, text, _index in _section_texts(draft):
        cited.update(int(match.group(1)) for match in CITATION_PATTERN.finditer(text or ""))

    valid_cited = sorted(number for number in cited if number in reference_by_number)
    if not valid_cited:
        return draft, [dict(item) for item in references], [], {}

    mapping = {old: new for new, old in enumerate(valid_cited, start=1)}
    kept: list[dict[str, Any]] = []
    for old in valid_cited:
        item = dict(reference_by_number[old])
        item["number"] = mapping[old]
        kept.append(item)

    def _replace(match: re.Match[str]) -> str:
        old = int(match.group(1))
        if old in mapping:
            return f"[[{mapping[old]}]]"
        return match.group(0)

    for container, text, index in _section_texts(draft):
        container[index] = CITATION_PATTERN.sub(_replace, text or "")

    unused = [
        dict(reference_by_number[number])
        for number in sorted(reference_by_number)
        if number not in mapping
    ]
    return draft, kept, unused, mapping


def cited_source_ids(draft: ReportDraft, references: list[dict[str, Any]]) -> list[str]:
    """Return source IDs cited in the draft, in reference-number order."""
    cited: set[int] = set()
    for _container, text, _index in _section_texts(draft):
        cited.update(int(match.group(1)) for match in CITATION_PATTERN.finditer(text or ""))
    ordered: list[str] = []
    for index, reference in enumerate(references, start=1):
        number = int(reference.get("number") or index)
        source_id = str(reference.get("id") or "")
        if number in cited and source_id and source_id not in ordered:
            ordered.append(source_id)
    return ordered


def build_reference_summary(
    *,
    sources: list[dict[str, Any]],
    evidence_source_ids: set[str],
    finding_source_ids: set[str],
    cited_source_ids: list[str],
    duplicate_groups: list[dict[str, Any]] | None = None,
    unused: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build lifecycle counts from real stored records, never from guesses."""
    discovered = len(sources)
    verified_statuses = {"verified"}
    verified = sum(
        1
        for source in sources
        if (source.get("verification") or {}).get("status") == "verified" or source.get("verificationStatus") == "verified"
    )
    partially_verified = sum(
        1
        for source in sources
        if (source.get("verification") or {}).get("status") == "partially_verified"
        or source.get("verificationStatus") == "partially_verified"
    )
    accepted = sum(1 for source in sources if source.get("accepted"))
    with_evidence = len({sid for sid in evidence_source_ids if sid})
    used_in_findings = len({sid for sid in finding_source_ids if sid})
    cited = len({sid for sid in cited_source_ids if sid})
    invalid = sum(
        1
        for source in sources
        if not str(source.get("url") or "").lower().startswith(("http://", "https://"))
    )
    unused_refs = [
        {
            "id": str(item.get("id") or ""),
            "title": str(item.get("title") or ""),
            "url": str(item.get("url") or ""),
            "number": item.get("number"),
            "reason": item.get("reason") or "Accepted source was not cited in the final report.",
        }
        for item in (unused or [])
    ]
    total_citations = sum(int(ref.get("citationCount") or 0) for ref in (unused or []))
    del total_citations
    return {
        "discovered": discovered,
        "verified": verified,
        "partiallyVerified": partially_verified,
        "accepted": accepted,
        "withEvidence": with_evidence,
        "usedInFindings": used_in_findings,
        "citedInReport": cited,
        "unused": len(unused_refs),
        "unusedReferences": unused_refs,
        "duplicates": len(duplicate_groups or []),
        "duplicateGroups": list(duplicate_groups or []),
        "invalid": invalid,
        "excluded": max(0, discovered - accepted),
    }


__all__ = [
    "build_reference_summary",
    "cited_source_ids",
    "duplicate_keys",
    "extract_doi",
    "find_duplicate_sources",
    "normalize_title",
    "prune_unused_references",
]
