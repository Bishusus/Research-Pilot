"""Research project, question and workflow event models."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, utcnow
from app.utils.ids import new_id

JSONType = JSON().with_variant(JSONB(), "postgresql")

# Internal workflow statuses. The API maps these to the statuses the frontend understands.
STATUS_AWAITING_PLAN = "awaiting_plan_approval"
STATUS_RESEARCHING = "researching"
STATUS_AWAITING_FINDINGS = "awaiting_findings_approval"
STATUS_FINDINGS_APPROVED = "findings_approved"
STATUS_GENERATING_REPORT = "generating_report"
STATUS_COMPLETED = "completed"
STATUS_CANCELLED = "cancelled"
STATUS_FAILED = "failed"

TERMINAL_STATUSES = {STATUS_COMPLETED, STATUS_CANCELLED, STATUS_FAILED}
REVIEW_STATUSES = {STATUS_AWAITING_FINDINGS, STATUS_FINDINGS_APPROVED}


class Research(Base, TimestampMixin):
    __tablename__ = "research"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("rs"))
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    original_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    research_objective: Mapped[str] = mapped_column(Text, nullable=False, default="")
    research_depth: Mapped[str] = mapped_column(String(20), nullable=False, default="standard")
    report_type: Mapped[str] = mapped_column(String(20), nullable=False, default="general")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default=STATUS_AWAITING_PLAN)
    progress: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    current_stage: Mapped[str | None] = mapped_column(String(40), nullable=True)

    # Full frontend ResearchConfig plus plan metadata and generated synthesis.
    config: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    plan_meta: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)

    findings_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    follow_up_notes: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False, default=list)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    plan_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)

    questions: Mapped[list["ResearchQuestion"]] = relationship(
        "ResearchQuestion",
        back_populates="research",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ResearchQuestion.order_index",
        lazy="selectin",
    )
    sources: Mapped[list["ResearchSource"]] = relationship(
        "ResearchSource",
        back_populates="research",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )
    reports: Mapped[list["Report"]] = relationship(
        "Report",
        back_populates="research",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )

    __table_args__ = (
        Index("ix_research_status_created", "status", "created_at"),
        Index("ix_research_created_at", "created_at"),
    )


class ResearchQuestion(Base, TimestampMixin):
    __tablename__ = "research_questions"

    id: Mapped[str] = mapped_column(String(48), primary_key=True, default=lambda: new_id("q"))
    research_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("research.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    findings: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_ids: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    confidence: Mapped[str | None] = mapped_column(String(20), nullable=True)
    coverage_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    coverage: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    research: Mapped[Research] = relationship("Research", back_populates="questions")

    __table_args__ = (Index("ix_research_questions_research_order", "research_id", "order_index"),)


class ResearchEvent(Base):
    """Persisted progress snapshot. Enables SSE replay and reconnection recovery."""

    __tablename__ = "research_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    research_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("research.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(30), nullable=False, default="progress")
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    stage: Mapped[str | None] = mapped_column(String(40), nullable=True)
    progress: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (Index("ix_research_events_research_id_id", "research_id", "id"),)
