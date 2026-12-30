"""Report writer and section rewriter with citation validation."""

from __future__ import annotations

import logging
import re

from dataclasses import dataclass
from typing import Any

from app.core.errors import LLMError, LLMOutputTruncatedError
from app.llm.model import StructuredLLM
from app.llm.prompts import (
    REPORT_REVISION_SYSTEM,
    SECTION_REGENERATION_SYSTEM,
    WRITER_SYSTEM,
    report_revision_prompt,
    section_regeneration_prompt,
    writer_prompt,
)
from app.schemas.planning import ResearchConfigSchema
from app.schemas.report import ReportDraft, ReportRegenerationDraft, SectionDraft
from app.utils.text import CITATION_PATTERN, normalize_whitespace, quantitative_tokens, sanitize_citations

# (frontend section id, display heading, ReportDraft attribute)
SECTION_SPECS: list[tuple[str, str, str]] = [
    ("executive-summary", "Executive Summary", "executive_summary"),
    ("introduction", "Introduction", "introduction"),
    ("research-objectives", "Research Objectives", "research_objectives"),
    ("methodology", "Methodology", "methodology"),
    ("findings", "Main Research Findings", "findings"),
    ("analysis", "Detailed Analysis", "analysis"),
    ("discussion", "Discussion", "discussion"),
    ("limitations", "Limitations", "limitations"),
    ("conclusion", "Conclusion", "conclusion"),
    ("recommendations", "Recommendations", "recommendations"),
    ("future-research", "Future Research Directions", "future_research"),
]

SECTION_KEYS = {key for key, _, _ in SECTION_SPECS}
SECTION_TITLES = {key: title for key, title, _ in SECTION_SPECS}


def _reference_text(reference: dict[str, Any]) -> str:
    return " ".join(
        str(reference.get(key) or "")
        for key in ("title", "snippet", "extractedContent", "extracted_content", "content")
    ).replace(",", "").lower()


def _verified_source_ids(result: dict[str, Any], claims: list[dict[str, Any]] | None) -> set[str]:
    ids: set[str] = set()
    for claim in claims or []:
        for key in ("sourceIds", "source_ids"):
            ids.update(str(item) for item in (claim.get(key) or []))
    for finding in result.get("findings") or []:
        for key in ("sourceIds", "source_ids"):
            ids.update(str(item) for item in (finding.get(key) or []))
    for discovery in result.get("keyDiscoveries") or []:
        for key in ("sourceIds", "source_ids"):
            ids.update(str(item) for item in (discovery.get(key) or []))
    for statistic in result.get("statistics") or []:
        for key in ("sourceIds", "source_ids"):
            ids.update(str(item) for item in (statistic.get(key) or []))
    for question in result.get("questionFindings") or []:
        for key in ("supportingSourceIds", "supporting_source_ids"):
            ids.update(str(item) for item in (question.get(key) or []))
    for contradiction in result.get("contradictions") or []:
        for key in ("sourceIds", "source_ids"):
            ids.update(str(item) for item in (contradiction.get(key) or []))
    return ids


def add_supporting_citations(
    draft: ReportDraft,
    references: list[dict[str, Any]],
    result: dict[str, Any],
    claims: list[dict[str, Any]] | None,
) -> int:
    """Add a citation to an uncited numeric sentence only when exactly one verified reference contains that number."""
    verified_ids = _verified_source_ids(result, claims)
    ref_entries: list[tuple[int, str, bool]] = []
    for index, reference in enumerate(references, start=1):
        number = int(reference.get("number") or index)
        ref_entries.append((number, _reference_text(reference), str(reference.get("id") or "") in verified_ids))
    added = 0

    def _ground_sentence(sentence: str) -> str:
        nonlocal added
        if CITATION_PATTERN.search(sentence):
            return sentence
        tokens = quantitative_tokens(sentence)
        if not tokens:
            return sentence
        matches = [
            number
            for number, text, verified in ref_entries
            if verified and all(token.lower() in text for token in tokens)
        ]
        if len(matches) != 1:
            return sentence
        citation = f"[[{matches[0]}]]"
        stripped = sentence.rstrip()
        if not stripped:
            return sentence
        added += 1
        if stripped[-1] in ".!?":
            return f"{stripped[:-1]} {citation}{stripped[-1]}"
        return f"{stripped} {citation}"

    def _ground_item(item: str) -> str:
        normalized = normalize_whitespace(item)
        if not normalized:
            return normalized
        parts = re.split(r"(?<=[.!?])\s+", normalized)
        return " ".join(_ground_sentence(part) for part in parts if part.strip())

    for _key, _heading, attribute in SECTION_SPECS:
        section: SectionDraft = getattr(draft, attribute)
        section.paragraphs = [_ground_item(item) for item in section.paragraphs if normalize_whitespace(item)]
        section.bullets = [_ground_item(item) for item in section.bullets if normalize_whitespace(item)]
    return added


@dataclass
class ReportValidation:
    sections: list[dict[str, Any]]
    citation_count: int
    invalid_citations_removed: int


def _clean_section(section: SectionDraft, max_reference: int) -> tuple[list[str], list[str] | None, int]:
    removed = 0
    paragraphs: list[str] = []
    for paragraph in section.paragraphs:
        raw = normalize_whitespace(paragraph)
        if not raw:
            continue
        before = len(CITATION_PATTERN.findall(raw))
        cleaned = sanitize_citations(raw, max_reference)
        removed += before - len(CITATION_PATTERN.findall(cleaned))
        if cleaned:
            paragraphs.append(cleaned)
    bullets: list[str] = []
    for bullet in section.bullets:
        raw = normalize_whitespace(bullet)
        if not raw:
            continue
        before = len(CITATION_PATTERN.findall(raw))
        cleaned = sanitize_citations(raw, max_reference)
        removed += before - len(CITATION_PATTERN.findall(cleaned))
        if cleaned:
            bullets.append(cleaned)
    return paragraphs, (bullets or None), removed


def validate_report_draft(draft: ReportDraft, reference_count: int, *, require_citations: bool = True) -> ReportValidation:
    """Clean citations and guarantee that every required section has content."""
    if reference_count < 1:
        raise LLMError("Cannot validate a report without references.")
    sections: list[dict[str, Any]] = []
    citation_count = 0
    invalid_removed = 0
    for order, (key, heading, attribute) in enumerate(SECTION_SPECS):
        section_draft: SectionDraft = getattr(draft, attribute)
        paragraphs, bullets, removed = _clean_section(section_draft, reference_count)
        invalid_removed += removed
        if not paragraphs:
            raise LLMError(f"The generated report is incomplete: section '{heading}' has no usable content.")
        combined = " ".join(paragraphs + (bullets or []))
        citation_count += len(CITATION_PATTERN.findall(combined))
        sections.append(
            {
                "section_key": key,
                "heading": heading,
                "content": paragraphs,
                "bullets": bullets,
                "section_order": order,
            }
        )
    if require_citations and citation_count == 0:
        raise LLMError("The generated report did not include any inline citations, so it was not saved.")
    return ReportValidation(sections=sections, citation_count=citation_count, invalid_citations_removed=invalid_removed)


def clean_regenerated_section(draft: SectionDraft, reference_count: int) -> tuple[list[str], list[str] | None]:
    paragraphs, bullets, _removed = _clean_section(draft, reference_count)
    if not paragraphs:
        raise LLMError("The rewritten section was empty, so the report was not changed.")
    return paragraphs, bullets


class WriterAgent:
    def __init__(self, llm: StructuredLLM) -> None:
        self.llm = llm

    async def generate_report(
        self,
        config: ResearchConfigSchema,
        plan: dict[str, Any],
        result: dict[str, Any],
        references: list[dict[str, Any]],
        claims: list[dict[str, Any]] | None = None,
        workflow_context: dict[str, Any] | None = None,
    ) -> tuple[ReportDraft, ReportValidation]:
        last_error: Exception | None = None
        use_compact = False
        for _attempt in range(3):
            try:
                draft = await self.llm.structured(
                    ReportDraft,
                    system=WRITER_SYSTEM,
                    user=writer_prompt(config, plan, result, references, claims, workflow_context, compact=use_compact),
                )
                if not draft.research_objectives.paragraphs:
                    draft.research_objectives.paragraphs = [
                        f"This report addresses the approved research objectives: {config.objectives}"
                    ]
                    questions = [
                        str(item.get("text") or item.get("question") or "").strip()
                        for item in (plan.get("questions") or [])
                    ]
                    draft.research_objectives.bullets = [q for q in questions if q] or None
                add_supporting_citations(draft, references, result, claims)
                validation = validate_report_draft(draft, len(references))
                return draft, validation
            except LLMOutputTruncatedError as exc:
                last_error = exc
                if use_compact:
                    raise
                use_compact = True
                logging.getLogger(__name__).warning(
                    "Report draft hit the output limit on attempt %s; retrying once in compact mode.", _attempt + 1
                )
            except LLMError as exc:
                last_error = exc
                logging.getLogger(__name__).warning("Report draft validation failed on attempt %s: %s", _attempt + 1, exc)
        assert last_error is not None
        raise last_error

    async def revise_report(
        self,
        *,
        config: ResearchConfigSchema,
        plan: dict[str, Any],
        result: dict[str, Any],
        references: list[dict[str, Any]],
        claims: list[dict[str, Any]] | None,
        previous_draft: ReportDraft,
        evaluation: dict[str, Any],
        workflow_context: dict[str, Any] | None = None,
    ) -> tuple[ReportDraft, ReportValidation]:
        """Rewrite the whole report after a failed quality evaluation. Bounded by the caller."""
        last_error: Exception | None = None
        use_compact = False
        for _attempt in range(2):
            try:
                draft = await self.llm.structured(
                    ReportDraft,
                    system=REPORT_REVISION_SYSTEM,
                    user=report_revision_prompt(
                        config,
                        plan,
                        result,
                        references,
                        claims,
                        previous_draft.model_dump(by_alias=True),
                        evaluation,
                        workflow_context,
                        compact=use_compact,
                    ),
                )
                if not draft.research_objectives.paragraphs:
                    draft.research_objectives.paragraphs = [
                        f"This report addresses the approved research objectives: {config.objectives}"
                    ]
                add_supporting_citations(draft, references, result, claims)
                validation = validate_report_draft(draft, len(references))
                return draft, validation
            except LLMOutputTruncatedError as exc:
                last_error = exc
                if use_compact:
                    raise
                use_compact = True
                logging.getLogger(__name__).warning(
                    "Report revision hit the output limit on attempt %s; retrying once in compact mode.", _attempt + 1
                )
            except LLMError as exc:
                last_error = exc
                logging.getLogger(__name__).warning(
                    "Report revision validation failed on attempt %s: %s", _attempt + 1, exc
                )
        assert last_error is not None
        raise last_error

    async def regenerate_section(
        self,
        *,
        config: ResearchConfigSchema,
        report_title: str,
        section_key: str,
        current_content: list[str],
        bullets: list[str],
        result: dict[str, Any],
        references: list[dict[str, Any]],
        claims: list[dict[str, Any]] | None = None,
    ) -> tuple[list[str], list[str] | None]:
        if section_key not in SECTION_TITLES:
            raise LLMError(f"Section '{section_key}' cannot be regenerated.")
        if not references:
            raise LLMError("This report has no references to ground a rewrite.")
        draft = await self.llm.structured(
            ReportRegenerationDraft,
            system=SECTION_REGENERATION_SYSTEM,
            user=section_regeneration_prompt(
                config=config,
                report_title=report_title,
                section_title=SECTION_TITLES[section_key],
                current_content=current_content,
                bullets=bullets,
                result=result,
                references=references,
                claims=claims,
            ),
        )
        section = SectionDraft(paragraphs=draft.paragraphs, bullets=draft.bullets)
        # Reuse the same unique-reference grounding for manually regenerated sections.
        temp = ReportDraft(
            title=report_title,
            subtitle=report_title,
            executive_summary=section,
            introduction=section,
            research_objectives=section,
            methodology=section,
            findings=section,
            analysis=section,
            discussion=section,
            limitations=section,
            conclusion=section,
            recommendations=section,
            future_research=section,
        )
        add_supporting_citations(temp, references, result, claims)
        target_attribute = next(attr for key, _heading, attr in SECTION_SPECS if key == section_key)
        return clean_regenerated_section(getattr(temp, target_attribute), len(references))
