"""Collected web source model."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, JSON, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, utcnow
from app.utils.ids import new_id

JSONType = JSON().with_variant(JSONB(), "postgresql")


class ResearchSource(Base):
    __tablename__ = "research_sources"

    id: Mapped[str] = mapped_column(String(48), primary_key=True, default=lambda: new_id("src"))
    research_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("research.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[str | None] = mapped_column(
        String(48), ForeignKey("research_questions.id", ondelete="SET NULL"), nullable=True
    )

    title: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    published_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    author: Mapped[str | None] = mapped_column(String(255), nullable=True)
    snippet: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source_type: Mapped[str] = mapped_column(String(20), nullable=False, default="other")

    extracted_content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    relevance_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    credibility_assessment: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    accepted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Source verification and explicit per-criterion evaluation (not proof of trust).
    verification_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    verification: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    evaluation_criteria: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    search_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Original search metadata (query, Tavily score, extraction status, ...).
    source_metadata: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    research: Mapped["Research"] = relationship("Research", back_populates="sources")  # type: ignore[name-defined]

    __table_args__ = (
        UniqueConstraint("research_id", "url", name="uq_research_source_url"),
        Index("ix_research_sources_research_accepted", "research_id", "accepted"),
    )
