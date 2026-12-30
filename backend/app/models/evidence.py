"""Evidence, finding, claim and report-evaluation models."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, utcnow
from app.utils.ids import new_id

JSONType = JSON().with_variant(JSONB(), "postgresql")


class EvidenceItem(Base):
    __tablename__ = "evidence_items"

    id: Mapped[str] = mapped_column(String(48), primary_key=True, default=lambda: new_id("ev"))
    research_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("research.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[str] = mapped_column(
        String(48), ForeignKey("research_sources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    research_question_id: Mapped[str | None] = mapped_column(
        String(48), ForeignKey("research_questions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    claim: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_text: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(30), nullable=False, default="qualitative")
    numerical_value: Mapped[str | None] = mapped_column(String(80), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(80), nullable=True)
    population_or_sample: Mapped[str | None] = mapped_column(Text, nullable=True)
    sample_size: Mapped[str | None] = mapped_column(String(200), nullable=True)
    comparison_group: Mapped[str | None] = mapped_column(Text, nullable=True)
    methodology: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    publication_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    limitations: Mapped[str] = mapped_column(Text, nullable=False, default="")
    confidence: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (Index("ix_evidence_research_source", "research_id", "source_id"),)


class ResearchFinding(Base):
    __tablename__ = "research_findings"

    id: Mapped[str] = mapped_column(String(48), primary_key=True, default=lambda: new_id("fnd"))
    research_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("research.id", ondelete="CASCADE"), nullable=False, index=True
    )
    research_question_id: Mapped[str | None] = mapped_column(
        String(48), ForeignKey("research_questions.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_ids: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    source_ids: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    question_ids: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    confidence: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    limitations: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ResearchClaim(Base):
    __tablename__ = "research_claims"

    id: Mapped[str] = mapped_column(String(48), primary_key=True, default=lambda: new_id("clm"))
    research_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("research.id", ondelete="CASCADE"), nullable=False, index=True
    )
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_ids: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    source_ids: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    confidence: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    verification_status: Mapped[str] = mapped_column(String(20), nullable=False, default="unverified")
    question_id: Mapped[str | None] = mapped_column(String(48), nullable=True)
    limitations: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ReportEvaluation(Base):
    __tablename__ = "report_evaluations"

    id: Mapped[str] = mapped_column(String(48), primary_key=True, default=lambda: new_id("eval"))
    report_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    research_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("research.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    overall_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    scores: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    identified_issues: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    improvement_suggestions: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    critical_failures: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    strengths: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    weaknesses: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    findings: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    dimension_details: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False, default=list)
    revision_priority: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False, default=list)
    deterministic_checks: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    evaluator: Mapped[str] = mapped_column(String(40), nullable=False, default="deterministic+llm")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (Index("ix_report_evaluations_report_attempt", "report_id", "attempt"),)
