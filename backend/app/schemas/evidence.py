"""Source verification, evidence, coverage, finding and claim schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, field_validator

from app.schemas.common import CamelModel
from app.schemas.planning import ConfidenceLevel

VerificationStatus = Literal["pending", "verified", "partially_verified", "unverified"]
CoverageStatus = Literal[
    "fully_supported",
    "partially_supported",
    "insufficient_evidence",
    "conflicting_evidence",
]
EvidenceType = Literal[
    "statistical",
    "qualitative",
    "comparative",
    "historical",
    "expert_opinion",
    "research_conclusion",
]
ClaimVerificationStatus = Literal["verified", "unverified", "unsupported", "inference"]
EvidenceStrength = Literal["strong", "moderate", "weak", "conflicting", "insufficient"]


class SourceVerificationSchema(CamelModel):
    """What the verification stage could and could not establish about a source."""

    status: VerificationStatus = "unverified"
    accessible: bool = False
    content_available: bool = False
    final_url: str | None = None
    verified_title: str | None = None
    verified_author: str | None = None
    verified_publisher: str | None = None
    verified_published_at: str | None = None
    source_category: str = "other"
    relevant_to_question: bool = False
    supports_research: bool = False
    extraction_status: str = "unknown"
    prompt_injection_flags: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class CriterionAssessment(CamelModel):
    score: float = Field(default=0, ge=0, le=100)
    basis: str = ""
    basis_type: Literal["metadata", "heuristic", "llm_assessment"] = "heuristic"


class SourceCriteriaSchema(CamelModel):
    relevance: CriterionAssessment
    recency: CriterionAssessment
    methodological_transparency: CriterionAssessment
    authority_expertise: CriterionAssessment
    independence: CriterionAssessment
    evidence_quality: CriterionAssessment
    conflict_of_interest: CriterionAssessment


class EvidenceItemDraft(CamelModel):
    """Structured LLM output for one extracted evidence item."""

    source_id: str
    research_question_id: str | None = None
    claim: str = Field(min_length=8, max_length=700)
    supporting_text: str = Field(min_length=8, max_length=2200)
    evidence_type: EvidenceType = "qualitative"
    numerical_value: str | None = Field(default=None, max_length=80)
    unit: str | None = Field(default=None, max_length=80)
    population_or_sample: str | None = Field(default=None, max_length=300)
    sample_size: str | None = Field(default=None, max_length=200)
    comparison_group: str | None = Field(default=None, max_length=300)
    methodology: str | None = Field(default=None, max_length=400)
    source_location: str | None = Field(default=None, max_length=200)
    publication_date: str | None = Field(default=None, max_length=80)
    limitations: str = Field(default="", max_length=600)
    confidence: ConfidenceLevel = "medium"

    @field_validator("claim", "supporting_text", "limitations", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return " ".join(value.split()) if isinstance(value, str) else value


class EvidenceExtractionBatch(CamelModel):
    items: list[EvidenceItemDraft] = Field(default_factory=list, max_length=60)


class EvidenceItemSchema(CamelModel):
    evidence_id: str
    research_id: str
    source_id: str
    research_question_id: str | None = None
    claim: str
    supporting_text: str
    evidence_type: EvidenceType
    numerical_value: str | None = None
    unit: str | None = None
    population_or_sample: str | None = None
    sample_size: str | None = None
    comparison_group: str | None = None
    methodology: str | None = None
    source_location: str | None = None
    publication_date: str | None = None
    limitations: str = ""
    confidence: ConfidenceLevel = "medium"
    verified: bool = True


class ResearchCoverageSchema(CamelModel):
    question_id: str
    status: CoverageStatus
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    contradictory_evidence_ids: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    sufficient: bool = False
    additional_searches: int = 0
    # Strength and independence are computed from unique sources, not item counts.
    evidence_strength: EvidenceStrength = "insufficient"
    independence: dict[str, Any] = Field(default_factory=dict)


class EvidenceFindingDraft(CamelModel):
    title: str = Field(min_length=4, max_length=300)
    explanation: str = Field(min_length=20, max_length=2200)
    evidence_ids: list[str] = Field(default_factory=list, max_length=20)
    source_ids: list[str] = Field(default_factory=list, max_length=20)
    question_ids: list[str] = Field(default_factory=list, max_length=10)
    confidence: ConfidenceLevel = "medium"
    limitations: str = Field(default="", max_length=600)


class EvidenceFindingSchema(CamelModel):
    finding_id: str
    title: str
    explanation: str
    evidence_ids: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    question_ids: list[str] = Field(default_factory=list)
    confidence: ConfidenceLevel = "medium"
    limitations: str = ""


class ResearchClaimSchema(CamelModel):
    claim_id: str
    claim_text: str
    evidence_ids: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    confidence: ConfidenceLevel = "medium"
    verification_status: ClaimVerificationStatus = "unverified"
    question_id: str | None = None
    limitations: str = ""


class EvidenceListResponse(CamelModel):
    research_id: str
    evidence: list[EvidenceItemSchema] = Field(default_factory=list)
    coverage: list[ResearchCoverageSchema] = Field(default_factory=list)
    findings: list[EvidenceFindingSchema] = Field(default_factory=list)
    claims: list[ResearchClaimSchema] = Field(default_factory=list)


class DimensionFeedback(CamelModel):
    """LLM explanation for one quality dimension."""

    dimension: str = Field(min_length=3, max_length=40)
    explanation: str = Field(default="", max_length=400)
    problems: list[str] = Field(default_factory=list, max_length=5)
    examples: list[str] = Field(default_factory=list, max_length=3)
    recommendations: list[str] = Field(default_factory=list, max_length=3)


class ReportEvaluationDraft(CamelModel):
    """LLM assessment of the written report. Not proof of factual correctness."""

    relevance_score: int = Field(ge=0, le=100)
    coverage_score: int = Field(ge=0, le=100)
    evidence_score: int = Field(ge=0, le=100)
    citation_score: int = Field(ge=0, le=100)
    analytical_depth_score: int = Field(ge=0, le=100)
    consistency_score: int = Field(ge=0, le=100)
    writing_quality_score: int = Field(ge=0, le=100)
    statistical_reliability_score: int = Field(ge=0, le=100)
    completeness_score: int = Field(ge=0, le=100)
    source_quality_score: int = Field(default=60, ge=0, le=100)
    methodological_transparency_score: int = Field(default=60, ge=0, le=100)
    identified_issues: list[str] = Field(default_factory=list, max_length=12)
    critical_issues: list[str] = Field(default_factory=list, max_length=6)
    major_issues: list[str] = Field(default_factory=list, max_length=8)
    minor_issues: list[str] = Field(default_factory=list, max_length=6)
    strengths: list[str] = Field(default_factory=list, max_length=6)
    weaknesses: list[str] = Field(default_factory=list, max_length=8)
    improvement_suggestions: list[str] = Field(default_factory=list, max_length=10)
    dimension_feedback: list[DimensionFeedback] = Field(default_factory=list, max_length=11)


class EvaluationActionSchema(CamelModel):
    priority: int = 1
    severity: Literal["critical", "major", "minor"] = "major"
    issue: str = ""
    recommended_change: str = ""
    affected_sections: list[str] = Field(default_factory=list)


class DimensionDetailSchema(CamelModel):
    key: str
    label: str
    score: float = 0
    explanation: str = ""
    problems: list[str] = Field(default_factory=list)
    examples: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    source: str = "deterministic"


class ReportEvaluationSchema(CamelModel):
    evaluation_id: str | None = None
    overall_score: float = 0
    relevance_score: float = 0
    coverage_score: float = 0
    evidence_score: float = 0
    citation_score: float = 0
    analytical_depth_score: float = 0
    consistency_score: float = 0
    writing_quality_score: float = 0
    statistical_reliability_score: float = 0
    completeness_score: float = 0
    source_quality_score: float = 0
    methodological_transparency_score: float = 0
    identified_issues: list[str] = Field(default_factory=list)
    improvement_suggestions: list[str] = Field(default_factory=list)
    critical_failures: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    findings: dict[str, list[str]] = Field(default_factory=dict)
    dimension_details: list[DimensionDetailSchema] = Field(default_factory=list)
    revision_priority: list[EvaluationActionSchema] = Field(default_factory=list)
    deterministic_checks: dict[str, Any] = Field(default_factory=dict)
    passed: bool = False
    attempt: int = 1
    evaluator: str = "deterministic+llm"
    disclaimer: str = (
        "Automated quality assessment. Deterministic checks verify citations, structure and number traceability; "
        "LLM scores are judgements, not proof of factual correctness."
    )
    created_at: str | None = None
