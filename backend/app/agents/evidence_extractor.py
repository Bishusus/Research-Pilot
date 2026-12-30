"""Evidence extraction and deterministic grounding validation.

Only passages that actually appear in the stored source text are accepted.
Numerical evidence must preserve its value and unit; missing sample context is
flagged instead of invented. An opinion stays an expert opinion.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.llm.model import StructuredLLM
from app.llm.prompts import EVIDENCE_EXTRACTION_SYSTEM, evidence_extraction_prompt
from app.schemas.evidence import EvidenceExtractionBatch, EvidenceItemDraft
from app.schemas.planning import ResearchConfigSchema
from app.utils.text import iso, normalize_whitespace, parse_date

logger = logging.getLogger(__name__)

WORD_PATTERN = re.compile(r"[a-z0-9]+")


def _norm_words(text: str) -> str:
    return " ".join(WORD_PATTERN.findall((text or "").lower()))


def _numeric_tokens(text: str) -> list[str]:
    return [token.replace(",", "") for token in re.findall(r"\d+(?:[.,]\d+)?", text or "")]


@dataclass
class EvidenceValidationResult:
    valid: bool
    item: dict[str, Any] | None = None
    reason: str | None = None


def validate_evidence_draft(
    draft: EvidenceItemDraft,
    source: dict[str, Any],
    *,
    valid_question_ids: set[str],
    publication_date: datetime | None = None,
) -> EvidenceValidationResult:
    """Validate one LLM evidence item against its source. Pure and unit-testable."""
    if not draft.source_id or draft.source_id != str(source.get("id") or ""):
        return EvidenceValidationResult(False, reason="unknown source reference")
    claim = normalize_whitespace(draft.claim)
    supporting = normalize_whitespace(draft.supporting_text)
    if len(claim) < 8 or len(supporting) < 8:
        return EvidenceValidationResult(False, reason="claim or supporting passage is empty")

    source_text = _norm_words(
        f"{source.get('title') or ''} {source.get('snippet') or ''} {source.get('extracted_content') or ''}"
    )
    support_norm = _norm_words(supporting)
    if not support_norm or support_norm not in source_text:
        return EvidenceValidationResult(False, reason="supporting passage is not present in the source")

    question_id = draft.research_question_id or source.get("question_id")
    if question_id and str(question_id) not in valid_question_ids:
        return EvidenceValidationResult(False, reason="unknown research question reference")
    if not question_id:
        return EvidenceValidationResult(False, reason="evidence is not linked to a research question")

    limitations = normalize_whitespace(draft.limitations)
    confidence = draft.confidence
    numerical_value = normalize_whitespace(draft.numerical_value) if draft.numerical_value else None
    unit = normalize_whitespace(draft.unit) if draft.unit else None
    population = normalize_whitespace(draft.population_or_sample) if draft.population_or_sample else None
    sample_size = normalize_whitespace(draft.sample_size) if draft.sample_size else None
    comparison_group = normalize_whitespace(draft.comparison_group) if draft.comparison_group else None
    methodology = normalize_whitespace(draft.methodology) if draft.methodology else None
    source_location = normalize_whitespace(draft.source_location) if draft.source_location else None

    if draft.evidence_type == "statistical":
        if not numerical_value or not unit:
            return EvidenceValidationResult(False, reason="statistical evidence is missing a value or unit")
        value_tokens = _numeric_tokens(numerical_value)
        if not value_tokens or not all(token in supporting.replace(",", "") for token in value_tokens):
            return EvidenceValidationResult(False, reason="numerical value is not present in the supporting passage")
        if not population:
            note = "Sample or population context was not stated in the source."
            limitations = f"{limitations} {note}".strip() if limitations else note
            if confidence == "high":
                confidence = "medium"
    elif numerical_value:
        value_tokens = _numeric_tokens(numerical_value)
        if not value_tokens or not all(token in supporting.replace(",", "") for token in value_tokens):
            return EvidenceValidationResult(False, reason="numerical value is not present in the supporting passage")

    resolved_date = parse_date(draft.publication_date) or publication_date
    item = {
        "source_id": draft.source_id,
        "research_question_id": str(question_id),
        "claim": claim,
        "supporting_text": supporting,
        "evidence_type": draft.evidence_type,
        "numerical_value": numerical_value,
        "unit": unit,
        "population_or_sample": population,
        "sample_size": sample_size,
        "comparison_group": comparison_group,
        "methodology": methodology,
        "source_location": source_location,
        "publication_date": iso(resolved_date) if resolved_date else None,
        "limitations": limitations,
        "confidence": confidence,
        "verified": True,
    }
    return EvidenceValidationResult(True, item=item)


@dataclass
class EvidenceExtractionOutcome:
    items: list[dict[str, Any]] = field(default_factory=list)
    rejected: int = 0
    rejected_reasons: list[str] = field(default_factory=list)
    llm_failed_batches: int = 0
    total_batches: int = 0


class EvidenceExtractor:
    def __init__(self, llm: StructuredLLM) -> None:
        self.llm = llm

    async def extract(
        self,
        config: ResearchConfigSchema,
        questions: list[dict[str, Any]],
        sources: list[dict[str, Any]],
        *,
        max_items_per_source: int = 4,
        batch_size: int = 4,
    ) -> EvidenceExtractionOutcome:
        outcome = EvidenceExtractionOutcome()
        if not sources:
            return outcome
        valid_question_ids = {str(question["id"]) for question in questions}
        source_by_id = {str(source["id"]): source for source in sources}
        chunks = [sources[i : i + max(1, batch_size)] for i in range(0, len(sources), max(1, batch_size))]
        outcome.total_batches = len(chunks)
        seen: set[tuple[str, str]] = set()
        counts_by_source: dict[str, int] = {}

        for chunk in chunks:
            try:
                batch = await self.llm.structured(
                    EvidenceExtractionBatch,
                    system=EVIDENCE_EXTRACTION_SYSTEM,
                    user=evidence_extraction_prompt(config, questions, chunk, max_items_per_source),
                )
            except Exception as exc:  # noqa: BLE001 - counted and surfaced; not treated as empty evidence
                logger.warning("Evidence extraction failed for a batch: %s", exc)
                outcome.llm_failed_batches += 1
                continue

            chunk_ids = {str(source["id"]) for source in chunk}
            for draft in batch.items:
                if draft.source_id not in chunk_ids:
                    outcome.rejected += 1
                    outcome.rejected_reasons.append("unknown source reference")
                    continue
                source = source_by_id[draft.source_id]
                published = parse_date(source.get("published_date"))
                result = validate_evidence_draft(
                    draft,
                    source,
                    valid_question_ids=valid_question_ids,
                    publication_date=published,
                )
                if not result.valid or result.item is None:
                    outcome.rejected += 1
                    outcome.rejected_reasons.append(result.reason or "invalid evidence")
                    continue
                key = (draft.source_id, result.item["claim"].lower())
                if key in seen:
                    continue
                if counts_by_source.get(draft.source_id, 0) >= max_items_per_source:
                    continue
                seen.add(key)
                counts_by_source[draft.source_id] = counts_by_source.get(draft.source_id, 0) + 1
                outcome.items.append(result.item)

        return outcome


__all__ = ["EvidenceExtractor", "EvidenceExtractionOutcome", "validate_evidence_draft"]
