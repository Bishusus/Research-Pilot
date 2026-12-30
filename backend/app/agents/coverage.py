"""Research question coverage evaluation and deterministic conflict signals."""

from __future__ import annotations

import re
from typing import Any

from app.agents.evidence_strength import assess_strength, build_independence
from app.schemas.evidence import ResearchCoverageSchema

POSITIVE_DIRECTIONS = {
    "increase", "increases", "increased", "increasing", "rise", "rises", "rose", "rising",
    "grow", "grows", "grew", "growth", "improve", "improves", "improved", "improvement",
    "benefit", "benefits", "gain", "gains", "higher", "positive", "expand", "expands",
}
NEGATIVE_DIRECTIONS = {
    "decrease", "decreases", "decreased", "decreasing", "decline", "declines", "declined",
    "fall", "falls", "fell", "falling", "reduce", "reduces", "reduced", "reduction",
    "worsen", "worsens", "worsened", "harm", "harms", "loss", "losses", "lower",
    "negative", "displace", "displaces", "displaced", "displacement", "shrink", "shrinks",
}
DIRECTION_WORDS = POSITIVE_DIRECTIONS | NEGATIVE_DIRECTIONS
NUMBER_WORDS = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "several", "many", "most"}
STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "about", "what", "which", "how", "are",
    "was", "were", "will", "can", "could", "should", "would", "their", "there", "have", "has", "been",
    "being", "between", "among", "than", "then", "also", "more", "most", "less", "over", "under", "does",
    "not", "but", "its", "our", "your", "you", "they", "them", "these", "those", "may", "might", "must",
    "when", "where", "why", "who", "a", "an", "of", "to", "in", "on", "by", "or", "as", "at", "is", "be",
    "it", "if", "we", "us", "i", "source", "sources", "study", "studies", "research", "evidence", "report",
    "reports", "found", "finds", "shows", "show", "data", "across", "among",
}


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z][a-z\-]{2,}", (text or "").lower())


def _direction(text: str) -> str | None:
    words = set(_words(text))
    pos = bool(words & POSITIVE_DIRECTIONS)
    neg = bool(words & NEGATIVE_DIRECTIONS)
    if pos and not neg:
        return "positive"
    if neg and not pos:
        return "negative"
    return None


def _subject_terms(text: str) -> set[str]:
    return {
        word
        for word in _words(text)
        if word not in STOPWORDS and word not in DIRECTION_WORDS and word not in NUMBER_WORDS and len(word) >= 4
    }


def evidence_conflicts(first: dict[str, Any], second: dict[str, Any]) -> bool:
    """Conservative deterministic conflict signal for opposing directions on a shared subject."""
    if str(first.get("source_id")) == str(second.get("source_id")):
        return False
    first_direction = _direction(str(first.get("claim") or ""))
    second_direction = _direction(str(second.get("claim") or ""))
    if not first_direction or not second_direction or first_direction == second_direction:
        return False
    shared = _subject_terms(str(first.get("claim") or "")) & _subject_terms(str(second.get("claim") or ""))
    return len(shared) >= 1


def evaluate_coverage(
    questions: list[dict[str, Any]],
    evidence: list[dict[str, Any]],
    *,
    min_evidence: int = 2,
    additional_searches: dict[str, int] | None = None,
    source_domains: dict[str, str] | None = None,
) -> list[ResearchCoverageSchema]:
    """Assess each question from extracted evidence. Missing evidence is never skipped."""
    searches = additional_searches or {}
    coverage: list[ResearchCoverageSchema] = []
    for question in questions:
        question_id = str(question["id"])
        items = [item for item in evidence if str(item.get("research_question_id") or "") == question_id]
        supporting_ids = [str(item["evidence_id"]) for item in items if item.get("evidence_id")]
        source_ids = list(dict.fromkeys(str(item.get("source_id")) for item in items if item.get("source_id")))
        contradictory: list[str] = []
        conflict_pairs: list[tuple[str, str]] = []
        for index, first in enumerate(items):
            for second in items[index + 1 :]:
                if evidence_conflicts(first, second):
                    conflict_pairs.append((str(first.get("evidence_id")), str(second.get("evidence_id"))))
                    for item in (first, second):
                        evidence_id = str(item.get("evidence_id"))
                        if evidence_id and evidence_id not in contradictory:
                            contradictory.append(evidence_id)

        missing: list[str] = []
        if not items:
            status = "insufficient_evidence"
            missing.append("No verified evidence items were extracted for this question.")
        elif conflict_pairs:
            status = "conflicting_evidence"
            missing.append(
                "Evidence conflicts on direction; check differences in populations, regions, time periods, "
                "definitions and methods before treating either finding as settled."
            )
        elif len(items) >= min_evidence and len(source_ids) >= 2:
            status = "fully_supported"
        else:
            status = "partially_supported"
            missing.append(
                f"Only {len(items)} evidence item(s) from {len(source_ids)} source(s) support this question; "
                "independent corroboration is limited."
            )
        independence = build_independence(items, source_domains)
        strength = assess_strength(independence, status)
        if items and independence["uniqueSources"] < len(items):
            missing.append(
                f"{len(items)} evidence item(s) come from {independence['uniqueSources']} unique source(s); "
                "repeated items from one publication are not independent corroboration."
            )
        coverage.append(
            ResearchCoverageSchema(
                question_id=question_id,
                status=status,
                supporting_evidence_ids=supporting_ids,
                contradictory_evidence_ids=contradictory,
                source_ids=source_ids,
                missing_information=missing,
                sufficient=status != "insufficient_evidence",
                additional_searches=int(searches.get(question_id, 0)),
                evidence_strength=strength,
                independence=independence,
            )
        )
    return coverage


__all__ = ["evaluate_coverage", "evidence_conflicts"]
