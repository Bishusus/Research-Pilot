"""Evidence synthesis with deterministic citation, evidence and statistic validation."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

from app.core.errors import LLMError, LLMOutputTruncatedError
from app.llm.model import StructuredLLM
from app.llm.prompts import SYNTHESIZER_SYSTEM, synthesis_prompt
from app.schemas.evidence import EvidenceFindingSchema, ResearchClaimSchema
from app.schemas.planning import ResearchConfigSchema
from app.schemas.source import (
    ContradictionSchema,
    KeyDiscoverySchema,
    QuestionFindingSchema,
    ResearchGapSchema,
    ResearchResultSchema,
    StatisticHighlightSchema,
    SynthesisDraft,
)
from app.utils.ids import new_id
from app.utils.text import normalize_whitespace, numeric_tokens, quantitative_tokens, sanitize_citations

logger = logging.getLogger(__name__)


def _is_truncation_error(exc: Exception) -> bool:
    if isinstance(exc, LLMOutputTruncatedError):
        return True
    text = str(exc).lower()
    return "length limit was reached" in text or "reached its output limit" in text


@dataclass
class SynthesisValidation:
    """What the post-processing step changed or rejected. Surfaced in activity logs."""

    dropped_statistics: int = 0
    missing_question_answers: int = 0
    low_confidence_claims: int = 0
    removed_citation_ids: int = 0
    removed_evidence_ids: int = 0
    dropped_findings: int = 0
    dropped_numeric_sentences: int = 0
    notes: list[str] = field(default_factory=list)


def _clean_claim(text: str) -> str:
    return normalize_whitespace(text)


def _row_question(row: dict[str, Any]) -> str:
    return str(row.get("questionId") or row.get("question_id") or "")


def build_claims(
    result: dict[str, Any],
    evidence: list[dict[str, Any]],
    source_ids: set[str],
) -> list[dict[str, Any]]:
    """Create claim-to-evidence/source records and verify every reference deterministically."""
    evidence_by_id: dict[str, dict[str, Any]] = {}
    for item in evidence:
        evidence_id = str(item.get("evidence_id") or item.get("id") or "")
        if evidence_id:
            evidence_by_id[evidence_id] = item

    claims: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _add(
        text: str,
        evidence_ids: list[str],
        sources: list[str],
        confidence: str,
        question_id: str | None = None,
        limitations: str = "",
    ) -> None:
        claim_text = _clean_claim(text)
        if len(claim_text) < 8 or claim_text.lower() in seen:
            return
        seen.add(claim_text.lower())
        kept_evidence = [item for item in dict.fromkeys(evidence_ids) if item in evidence_by_id]
        derived_sources = [
            str(evidence_by_id[item].get("source_id"))
            for item in kept_evidence
            if evidence_by_id[item].get("source_id")
        ]
        kept_sources = [item for item in dict.fromkeys(list(sources) + derived_sources) if item in source_ids]
        if kept_evidence and kept_sources:
            status = "verified"
            # A claim is verified only if every evidence item cited has a real source.
            if any(str(evidence_by_id[item].get("source_id")) not in source_ids for item in kept_evidence):
                status = "unverified"
        elif kept_evidence:
            status = "unverified"
        else:
            status = "unsupported"
        if confidence not in {"high", "medium", "low"}:
            confidence = "medium"
        claims.append(
            ResearchClaimSchema(
                claim_id=new_id("clm"),
                claim_text=claim_text[:1200],
                evidence_ids=kept_evidence,
                source_ids=kept_sources,
                confidence=confidence,  # type: ignore[arg-type]
                verification_status=status,  # type: ignore[arg-type]
                question_id=question_id,
                limitations=limitations[:600],
            ).model_dump(by_alias=True)
        )

    for finding in result.get("findings") or []:
        _add(
            str(finding.get("explanation") or ""),
            list(finding.get("evidenceIds") or []),
            list(finding.get("sourceIds") or []),
            str(finding.get("confidence") or "medium"),
            (finding.get("questionIds") or [None])[0],
            str(finding.get("limitations") or ""),
        )
    for discovery in result.get("keyDiscoveries") or []:
        _add(
            f"{discovery.get('title')}: {discovery.get('description')}",
            list(discovery.get("evidenceIds") or []),
            list(discovery.get("sourceIds") or []),
            str(discovery.get("confidence") or "medium"),
            None,
            str(discovery.get("limitations") or ""),
        )
    for question_finding in result.get("questionFindings") or []:
        _add(
            str(question_finding.get("findings") or ""),
            list(question_finding.get("evidenceIds") or []),
            list(question_finding.get("supportingSourceIds") or []),
            str(question_finding.get("confidence") or "medium"),
            question_finding.get("questionId"),
            str(question_finding.get("limitations") or ""),
        )
    for statistic in result.get("statistics") or []:
        _add(
            f"{statistic.get('label')}: {statistic.get('value')} — {statistic.get('description')}",
            list(statistic.get("evidenceIds") or []),
            list(statistic.get("sourceIds") or []),
            "medium",
            None,
        )
    for contradiction in result.get("contradictions") or []:
        _add(
            f"{contradiction.get('title')}: {contradiction.get('description')}",
            list(contradiction.get("evidenceIds") or []),
            list(contradiction.get("sourceIds") or []),
            str(contradiction.get("confidence") or "medium"),
            None,
        )
    return claims


def sanitize_synthesis(
    draft: SynthesisDraft,
    questions: list[dict[str, Any]],
    sources: list[dict[str, Any]],
    evidence: list[dict[str, Any]] | None = None,
    coverage: list[dict[str, Any]] | None = None,
) -> tuple[ResearchResultSchema, SynthesisValidation]:
    """Validate model output against the real source and evidence sets.

    Deterministic guarantees:
    - unknown source, question or evidence IDs are removed;
    - claims without a valid supporting source or evidence are qualified or dropped;
    - statistics must have a cited source whose text contains each numeric token;
    - every major finding is linked to extracted evidence when an evidence base exists.
    """
    validation = SynthesisValidation()
    source_by_id = {str(source["id"]): source for source in sources}
    valid_ids = set(source_by_id)
    evidence_provided = evidence is not None
    evidence_items = list(evidence or [])
    evidence_by_id: dict[str, dict[str, Any]] = {}
    for item in evidence_items:
        evidence_id = str(item.get("evidence_id") or item.get("id") or "")
        if evidence_id:
            evidence_by_id[evidence_id] = item
    coverage_by_question = {_row_question(row): row for row in (coverage or [])}

    def _source_text(ids: list[str]) -> str:
        parts: list[str] = []
        for source_id in ids:
            source = source_by_id.get(source_id)
            if not source:
                continue
            parts.append(str(source.get("title") or ""))
            parts.append(str(source.get("snippet") or ""))
            parts.append(str(source.get("extracted_content") or ""))
        return " ".join(parts).replace(",", "").lower()

    def _evidence_text(ids: list[str]) -> str:
        parts: list[str] = []
        for evidence_id in ids:
            item = evidence_by_id.get(evidence_id)
            if item:
                parts.append(str(item.get("claim") or ""))
                parts.append(str(item.get("supporting_text") or ""))
                parts.append(str(item.get("numerical_value") or ""))
        return " ".join(parts).replace(",", "").lower()

    def _grounded_numeric_text(text: str, source_ids: list[str], evidence_ids: list[str]) -> tuple[str, int]:
        """Remove narrative sentences whose quantitative claims are absent from cited evidence."""
        supported = f"{_source_text(source_ids)} {_evidence_text(evidence_ids)}".replace(",", "").lower()
        kept: list[str] = []
        removed = 0
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            tokens = quantitative_tokens(sentence)
            if tokens and any(token.lower() not in supported for token in tokens):
                removed += 1
                continue
            if sentence.strip():
                kept.append(sentence.strip())
        return " ".join(kept), removed

    def _clean_sources(ids: list[str]) -> list[str]:
        kept: list[str] = []
        for source_id in ids:
            if source_id in valid_ids:
                if source_id not in kept:
                    kept.append(source_id)
            else:
                validation.removed_citation_ids += 1
        return kept

    def _clean_evidence(ids: list[str]) -> list[str]:
        kept: list[str] = []
        for evidence_id in ids:
            if evidence_id in evidence_by_id:
                if evidence_id not in kept:
                    kept.append(evidence_id)
            else:
                validation.removed_evidence_ids += 1
        return kept

    def _derive_evidence(source_ids: list[str], question_id: str | None = None) -> list[str]:
        candidates: list[str] = []
        for item in evidence_items:
            evidence_id = str(item.get("evidence_id") or item.get("id") or "")
            if not evidence_id:
                continue
            if source_ids and str(item.get("source_id")) not in source_ids:
                continue
            if question_id and str(item.get("research_question_id")) not in {question_id, "", "None", "none"}:
                continue
            candidates.append(evidence_id)
        return candidates

    def _sources_from_evidence(evidence_ids: list[str]) -> list[str]:
        return list(
            dict.fromkeys(
                str(evidence_by_id[evidence_id].get("source_id"))
                for evidence_id in evidence_ids
                if evidence_id in evidence_by_id
                and str(evidence_by_id[evidence_id].get("source_id")) in valid_ids
            )
        )

    # --- Question findings: exactly one per research question, in order ---
    draft_by_question: dict[str, QuestionFindingSchema] = {}
    for finding in draft.question_findings:
        draft_by_question.setdefault(finding.question_id, finding)

    cleaned_findings: list[QuestionFindingSchema] = []
    for question in questions:
        question_id = str(question["id"])
        row = coverage_by_question.get(question_id) or {}
        coverage_status = str(row.get("status") or "")
        finding = draft_by_question.get(question_id)
        if finding is None:
            validation.missing_question_answers += 1
            cleaned_findings.append(
                QuestionFindingSchema(
                    question_id=question_id,
                    findings="No sufficient evidence was found in the reviewed sources to answer this question.",
                    answered=False,
                    supporting_source_ids=[],
                    evidence_ids=[],
                    coverage_status=coverage_status or "insufficient_evidence",
                    limitations="No extracted evidence addressed this question after the coverage check.",
                    confidence="low",
                )
            )
            continue
        supporting = _clean_sources(list(finding.supporting_source_ids))
        evidence_ids = _clean_evidence(list(finding.evidence_ids))
        if evidence_provided:
            if not evidence_ids:
                evidence_ids = _derive_evidence(supporting, question_id) or _derive_evidence(supporting)
            if evidence_ids:
                supporting = list(dict.fromkeys(supporting + _sources_from_evidence(evidence_ids)))
        text = _clean_claim(finding.findings) or "No sufficient evidence was found in the reviewed sources."
        if supporting or evidence_ids:
            text, removed_numeric = _grounded_numeric_text(text, supporting, evidence_ids)
            validation.dropped_numeric_sentences += removed_numeric
            if not text:
                text = "The answer relies on linked sources without a retained verifiable quantitative statement."
        limitations = _clean_claim(finding.limitations)
        if coverage_status == "insufficient_evidence" or (evidence_provided and not evidence_ids):
            validation.low_confidence_claims += 1
            answered = False
            if "insufficient" not in text.lower() and "no sufficient evidence" not in text.lower():
                text = f"{text} (Insufficient evidence: no verified evidence item supports a firm answer.)"
            if not limitations:
                limitations = "; ".join(row.get("missingInformation") or []) or "Evidence was insufficient."
        else:
            answered = bool(finding.answered and (supporting or not evidence_provided))
        if not supporting and not evidence_ids:
            validation.low_confidence_claims += 1
            answered = False
            if "low confidence" not in text.lower() and "insufficient" not in text.lower():
                text = f"{text} (Low confidence: no direct supporting source was linked to this answer.)"
        elif coverage_status == "conflicting_evidence":
            limitations = limitations or "Evidence conflicts; both sides and their differences must be reported."
        cleaned_findings.append(
            QuestionFindingSchema(
                question_id=question_id,
                findings=text,
                answered=answered,
                supporting_source_ids=supporting,
                evidence_ids=evidence_ids,
                coverage_status=coverage_status or None,
                limitations=limitations,
                confidence=finding.confidence if (supporting or evidence_ids) else "low",
            )
        )

    # --- Key discoveries ---
    discoveries: list[KeyDiscoverySchema] = []
    for discovery in draft.key_discoveries:
        title = _clean_claim(discovery.title)
        description = _clean_claim(discovery.description)
        if not title or not description:
            continue
        ids = _clean_sources(list(discovery.source_ids))
        evidence_ids = _clean_evidence(list(discovery.evidence_ids))
        if evidence_provided:
            if not evidence_ids:
                evidence_ids = _derive_evidence(ids)
            if not ids and evidence_ids:
                ids = _sources_from_evidence(evidence_ids)
            if not evidence_ids:
                validation.dropped_findings += 1
                validation.low_confidence_claims += 1
                continue
        if not ids and not evidence_ids:
            validation.low_confidence_claims += 1
            if "low-confidence" not in description.lower():
                description = f"{description} (Low-confidence finding: limited direct evidence in the reviewed sources.)"
            confidence = "low"
        else:
            confidence = discovery.confidence or ("high" if len(set(ids)) >= 2 else "medium")
        title, removed_title = _grounded_numeric_text(title, ids, evidence_ids)
        description, removed_description = _grounded_numeric_text(description, ids, evidence_ids)
        validation.dropped_numeric_sentences += removed_title + removed_description
        if not title or not description:
            validation.dropped_findings += 1
            continue
        discoveries.append(
            KeyDiscoverySchema(
                title=title,
                description=description,
                source_ids=ids,
                evidence_ids=evidence_ids,
                limitations=_clean_claim(discovery.limitations),
                confidence=confidence,
            )
        )

    # --- Evidence findings (major findings with explicit evidence mapping) ---
    findings: list[EvidenceFindingSchema] = []
    for finding in draft.evidence_findings:
        title = _clean_claim(finding.title)
        explanation = _clean_claim(finding.explanation)
        if len(title) < 4 or len(explanation) < 20:
            validation.dropped_findings += 1
            continue
        evidence_ids = _clean_evidence(list(finding.evidence_ids))
        ids = _clean_sources(list(finding.source_ids))
        if evidence_provided:
            if not evidence_ids:
                evidence_ids = _derive_evidence(ids)
            if not ids and evidence_ids:
                ids = _sources_from_evidence(evidence_ids)
            if not evidence_ids:
                validation.dropped_findings += 1
                validation.low_confidence_claims += 1
                continue
        title, removed_title = _grounded_numeric_text(title, ids, evidence_ids)
        explanation, removed_explanation = _grounded_numeric_text(explanation, ids, evidence_ids)
        validation.dropped_numeric_sentences += removed_title + removed_explanation
        if not title or len(explanation) < 20:
            validation.dropped_findings += 1
            continue
        question_ids = [qid for qid in finding.question_ids if qid in {str(q["id"]) for q in questions}]
        findings.append(
            EvidenceFindingSchema(
                finding_id=new_id("fnd"),
                title=title,
                explanation=explanation,
                evidence_ids=evidence_ids,
                source_ids=ids,
                question_ids=question_ids,
                confidence=finding.confidence if (ids or evidence_ids) else "low",
                limitations=_clean_claim(finding.limitations),
            )
        )
    if not findings and discoveries:
        # Keep a structured finding view for the frontend and report writer.
        for discovery in discoveries:
            findings.append(
                EvidenceFindingSchema(
                    finding_id=new_id("fnd"),
                    title=discovery.title,
                    explanation=discovery.description,
                    evidence_ids=list(discovery.evidence_ids),
                    source_ids=list(discovery.source_ids),
                    question_ids=[],
                    confidence=discovery.confidence or "medium",
                    limitations=discovery.limitations,
                )
            )

    # --- Statistics: must be stated verbatim in at least one cited source ---
    statistics: list[StatisticHighlightSchema] = []
    for stat in draft.statistics:
        label = _clean_claim(stat.label)
        value = _clean_claim(stat.value)
        description = _clean_claim(stat.description)
        tokens = numeric_tokens(value)
        ids = _clean_sources(list(stat.source_ids))
        evidence_ids = _clean_evidence(list(stat.evidence_ids))
        if not label or not value or not tokens or not ids:
            validation.dropped_statistics += 1
            continue
        if evidence_provided:
            if not evidence_ids:
                evidence_ids = [
                    str(item.get("evidence_id") or item.get("id"))
                    for item in evidence_items
                    if str(item.get("source_id")) in ids
                    and str(item.get("evidence_type")) in {"statistical", "comparative"}
                ][:3]
            if not evidence_ids:
                validation.dropped_statistics += 1
                continue
            if not all(token.lower() in _evidence_text(evidence_ids) for token in tokens):
                validation.dropped_statistics += 1
                continue
        cited_text = _source_text(ids)
        if not all(token.lower() in cited_text for token in tokens):
            validation.dropped_statistics += 1
            continue
        statistics.append(
            StatisticHighlightSchema(
                label=label,
                value=value,
                description=description,
                source_ids=ids,
                evidence_ids=evidence_ids,
                verified=True,
            )
        )

    # --- Contradictions ---
    contradictions: list[ContradictionSchema] = []
    for item in draft.contradictions:
        title = _clean_claim(item.title)
        description = _clean_claim(item.description)
        if not title or not description:
            continue
        ids = _clean_sources(list(item.source_ids))
        evidence_ids = _clean_evidence(list(item.evidence_ids))
        if evidence_provided:
            if not evidence_ids:
                evidence_ids = _derive_evidence(ids)
            if not ids and evidence_ids:
                ids = _sources_from_evidence(evidence_ids)
        if not ids and not evidence_ids:
            validation.low_confidence_claims += 1
            if "low-confidence" not in description.lower():
                description = f"{description} (Low-confidence tension: limited direct evidence in the reviewed sources.)"
            confidence = "low"
        else:
            confidence = item.confidence or ("high" if len(set(ids)) >= 2 else "medium")
        title, removed_title = _grounded_numeric_text(title, ids, evidence_ids)
        description, removed_description = _grounded_numeric_text(description, ids, evidence_ids)
        validation.dropped_numeric_sentences += removed_title + removed_description
        if not title or not description:
            continue
        contradictions.append(
            ContradictionSchema(
                title=title,
                description=description,
                source_ids=ids,
                evidence_ids=evidence_ids,
                differences=_clean_claim(item.differences),
                confidence=confidence,
            )
        )

    # --- Gaps ---
    gaps: list[ResearchGapSchema] = []
    for gap in draft.gaps:
        title = _clean_claim(gap.title)
        description = _clean_claim(gap.description)
        opportunity = _clean_claim(gap.opportunity)
        if title and description and opportunity:
            gaps.append(ResearchGapSchema(title=title, description=description, opportunity=opportunity))
    for row in coverage or []:
        if _row_question(row) and str(row.get("status")) == "insufficient_evidence":
            missing = "; ".join(row.get("missingInformation") or []) or "No sufficient evidence was extracted."
            if not any(missing.lower() in gap.description.lower() for gap in gaps):
                gaps.append(
                    ResearchGapSchema(
                        title="Insufficient evidence for an approved research question",
                        description=missing,
                        opportunity="Run a focused follow-up review with additional sources for this question.",
                    )
                )
    if not gaps:
        gaps.append(
            ResearchGapSchema(
                title="Further evidence is needed",
                description="The reviewed sources did not support a precise gap analysis.",
                opportunity="Commission a focused follow-up review using primary data.",
            )
        )

    coverage_rows = [
        dict(row) for row in (coverage or [])
    ]

    summary_text = _clean_claim(draft.executive_summary)
    summary_text, removed_summary = _grounded_numeric_text(
        summary_text,
        list(source_by_id),
        list(evidence_by_id),
    )
    validation.dropped_numeric_sentences += removed_summary
    summary = sanitize_citations(_clean_claim(summary_text), 0)
    result = ResearchResultSchema(
        executive_summary=summary,
        key_discoveries=discoveries,
        statistics=statistics,
        contradictions=contradictions,
        gaps=gaps,
        question_findings=cleaned_findings,
        coverage=coverage_rows,
        findings=[finding.model_dump(by_alias=True) for finding in findings],
        claims=[],
    )

    if validation.dropped_statistics:
        validation.notes.append(
            f"{validation.dropped_statistics} statistic(s) removed because the number was not found in the cited sources"
        )
    if validation.low_confidence_claims:
        validation.notes.append(f"{validation.low_confidence_claims} claim(s) marked low-confidence")
    if validation.removed_citation_ids:
        validation.notes.append(f"{validation.removed_citation_ids} unknown citation ID(s) removed")
    if validation.removed_evidence_ids:
        validation.notes.append(f"{validation.removed_evidence_ids} unknown evidence ID(s) removed")
    if validation.dropped_findings:
        validation.notes.append(f"{validation.dropped_findings} finding(s) removed because no evidence backed them")
    if validation.dropped_numeric_sentences:
        validation.notes.append(
            f"{validation.dropped_numeric_sentences} sentence(s) removed because they contained numbers not found in cited sources"
        )

    # Build and attach verified claim records.
    result.claims = build_claims(result.model_dump(by_alias=True), evidence_items, valid_ids)
    return result, validation


class SynthesizerAgent:
    def __init__(self, llm: StructuredLLM) -> None:
        self.llm = llm

    async def synthesize(
        self,
        config: ResearchConfigSchema,
        questions: list[dict[str, Any]],
        sources: list[dict[str, Any]],
        evidence: list[dict[str, Any]] | None = None,
        coverage: list[dict[str, Any]] | None = None,
    ) -> tuple[ResearchResultSchema, SynthesisValidation]:
        try:
            draft = await self.llm.structured(
                SynthesisDraft,
                system=SYNTHESIZER_SYSTEM,
                user=synthesis_prompt(config, questions, sources, evidence, coverage),
            )
        except LLMError as exc:
            if not _is_truncation_error(exc):
                raise
            # A cut-off response cannot be parsed. Retry the same stage once with
            # shorter evidence excerpts and strict word limits. If that also hits
            # the output limit, the error is raised and the run fails honestly.
            logger.warning("Synthesis output was truncated; retrying once with a compact prompt.")
            draft = await self.llm.structured(
                SynthesisDraft,
                system=SYNTHESIZER_SYSTEM,
                user=synthesis_prompt(config, questions, sources, evidence, coverage, compact=True),
            )
        return sanitize_synthesis(draft, questions, sources, evidence, coverage)


__all__ = ["SynthesizerAgent", "SynthesisValidation", "build_claims", "sanitize_synthesis"]
