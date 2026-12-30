"""Generated report and section models."""

from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, Boolean, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin
from app.utils.ids import new_id

JSONType = JSON().with_variant(JSONB(), "postgresql")


class Report(Base, TimestampMixin):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("rep"))
    research_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("research.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    subtitle: Mapped[str] = mapped_column(Text, nullable=False, default="")
    executive_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # Full document snapshot used for exports (sections, references, metadata).
    content: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="completed")
    saved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reference_ids: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    evaluation: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    revision_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    research: Mapped["Research"] = relationship("Research", back_populates="reports")  # type: ignore[name-defined]
    sections: Mapped[list["ReportSection"]] = relationship(
        "ReportSection",
        back_populates="report",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ReportSection.section_order",
        lazy="selectin",
    )

    __table_args__ = (Index("ix_reports_saved_created", "saved", "created_at"),)


class ReportSection(Base):
    __tablename__ = "report_sections"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("sec"))
    report_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Stable frontend key such as "executive-summary" or "findings".
    section_key: Mapped[str] = mapped_column(String(60), nullable=False)
    heading: Mapped[str] = mapped_column(String(300), nullable=False)
    content: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    bullets: Mapped[list[str] | None] = mapped_column(JSONType, nullable=True)
    section_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    report: Mapped[Report] = relationship("Report", back_populates="sections")

    __table_args__ = (
        UniqueConstraint("report_id", "section_key", name="uq_report_section_key"),
        Index("ix_report_sections_report_order", "report_id", "section_order"),
    )
