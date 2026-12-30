"""Source, evaluation and synthesis schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from typing import Any

from app.schemas.common import CamelModel
from app.schemas.evidence import EvidenceFindingDraft
from app.schemas.planning import ConfidenceLevel, QuestionStatus, SourceType

CredibilityLevel = Literal["high", "medium", "low"]


class SourceSchema(CamelModel):
    """Source shape used by the frontend."""

    id: str
    title: str
    url: str
    domain: str
    published_at: str | None = None
    author: str | None = None
    snippet: str = ""
    relevance: float = 0
    type: SourceType = "other"
    accepted: bool = False
    verification_status: str = "unverified"
    verification: dict[str, Any] | None = None
    evaluation_criteria: dict[str, Any] | None = None
    source_class: str | None = None
    rejection_reasons: list[str] = Field(default_factory=list)


class SourceDetailSchema(SourceSchema):
    extracted_content: str = ""
    credibility_assessment: dict | None = None
    search_score: float | None = None
    question_id: str | None = None
    evidence_count: int = 0


class SourceEvaluation(CamelModel):
    """A screening assessment, not a verified credibility certificate."""

    source_id: str
    relevance_score: float = Field(ge=0, le=100)
    credibility_score: float = Field(ge=0, le=100)
    credibility_level: CredibilityLevel = "medium"
    is_relevant: bool = True
    accepted: bool = False
    source_class: str = "other"
    rejection_reasons: list[str] = Field(default_factory=list)
    signals: list[str] = Field(default_factory=list)
    concerns: list[str] = Field(default_factory=list)
    criteria: dict[str, Any] = Field(default_factory=dict)
    disclaimer: str = (
        "Automated screening assessment based on available metadata and text. "
        "It is not an independently verified credibility rating."
    )


class LLMSourceJudgement(CamelModel):
    source_id: str
    relevance_score: int = Field(ge=0, le=100)
    credibility_level: CredibilityLevel
    credibility_notes: str = Field(default="", max_length=500)


class SourceEvaluationBatch(CamelModel):
    """Structured LLM output for source screening."""

    evaluations: list[LLMSourceJudgement] = Field(default_factory=list, max_length=80)


class KeyDiscoverySchema(CamelModel):
    title: str
    description: str
    source_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    limitations: str = ""
    confidence: ConfidenceLevel | None = None


class StatisticHighlightSchema(CamelModel):
    label: str
    value: str
    description: str
    source_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    verified: bool = True


class ContradictionSchema(CamelModel):
    title: str
    description: str
    source_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    differences: str = ""
    confidence: ConfidenceLevel | None = None


class ResearchGapSchema(CamelModel):
    title: str
    description: str
    opportunity: str


class QuestionFindingSchema(CamelModel):
    question_id: str
    findings: str
    answered: bool = True
    supporting_source_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    coverage_status: str | None = None
    limitations: str = ""
    confidence: ConfidenceLevel = "medium"


class SynthesisDraft(CamelModel):
    """Structured LLM output for synthesis. Validated before persistence."""

    executive_summary: str = Field(min_length=40, max_length=3000)
    question_findings: list[QuestionFindingSchema] = Field(min_length=1, max_length=12)
    key_discoveries: list[KeyDiscoverySchema] = Field(min_length=2, max_length=8)
    evidence_findings: list[EvidenceFindingDraft] = Field(default_factory=list, max_length=12)
    statistics: list[StatisticHighlightSchema] = Field(default_factory=list, max_length=10)
    contradictions: list[ContradictionSchema] = Field(default_factory=list, max_length=8)
    gaps: list[ResearchGapSchema] = Field(min_length=1, max_length=6)


class ResearchResultSchema(CamelModel):
    executive_summary: str
    key_discoveries: list[KeyDiscoverySchema] = Field(default_factory=list)
    statistics: list[StatisticHighlightSchema] = Field(default_factory=list)
    contradictions: list[ContradictionSchema] = Field(default_factory=list)
    gaps: list[ResearchGapSchema] = Field(default_factory=list)
    question_findings: list[QuestionFindingSchema] = Field(default_factory=list)
    coverage: list[dict[str, Any]] = Field(default_factory=list)
    findings: list[dict[str, Any]] = Field(default_factory=list)
    claims: list[dict[str, Any]] = Field(default_factory=list)


class QuestionFindingsSchema(CamelModel):
    id: str
    text: str
    status: QuestionStatus = "pending"
    findings: str | None = None
    source_ids: list[str] = Field(default_factory=list)
    confidence: ConfidenceLevel | None = None
    coverage_status: str | None = None
    coverage: dict[str, Any] | None = None


class FindingsResponse(CamelModel):
    research_id: str
    status: str
    workflow_status: str
    findings_approved: bool
    result: ResearchResultSchema | None = None
    questions: list[QuestionFindingsSchema] = Field(default_factory=list)
    sources: list[SourceSchema] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    coverage: list[dict[str, Any]] = Field(default_factory=list)
    findings: list[dict[str, Any]] = Field(default_factory=list)
    claims: list[dict[str, Any]] = Field(default_factory=list)


