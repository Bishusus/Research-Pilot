"""Initial ResearchPilot schema.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-26
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "research",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("original_prompt", sa.Text(), nullable=False),
        sa.Column("research_objective", sa.Text(), nullable=False),
        sa.Column("research_depth", sa.String(length=20), nullable=False),
        sa.Column("report_type", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("progress", sa.Float(), nullable=False),
        sa.Column("current_stage", sa.String(length=40), nullable=True),
        sa.Column("config", JSONType, nullable=False),
        sa.Column("plan_meta", JSONType, nullable=True),
        sa.Column("result", JSONType, nullable=True),
        sa.Column("findings_approved", sa.Boolean(), nullable=False),
        sa.Column("follow_up_notes", JSONType, nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("plan_approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_research")),
    )
    op.create_index("ix_research_status_created", "research", ["status", "created_at"], unique=False)
    op.create_index("ix_research_created_at", "research", ["created_at"], unique=False)

    op.create_table(
        "research_questions",
        sa.Column("id", sa.String(length=48), nullable=False),
        sa.Column("research_id", sa.String(length=40), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("findings", sa.Text(), nullable=True),
        sa.Column("source_ids", JSONType, nullable=False),
        sa.Column("confidence", sa.String(length=20), nullable=True),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["research_id"],
            ["research.id"],
            name=op.f("fk_research_questions_research_id_research"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_research_questions")),
    )
    op.create_index(op.f("ix_research_questions_research_id"), "research_questions", ["research_id"], unique=False)
    op.create_index("ix_research_questions_research_order", "research_questions", ["research_id", "order_index"], unique=False)

    op.create_table(
        "research_sources",
        sa.Column("id", sa.String(length=48), nullable=False),
        sa.Column("research_id", sa.String(length=40), nullable=False),
        sa.Column("question_id", sa.String(length=48), nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("domain", sa.String(length=255), nullable=False),
        sa.Column("published_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("author", sa.String(length=255), nullable=True),
        sa.Column("snippet", sa.Text(), nullable=False),
        sa.Column("source_type", sa.String(length=20), nullable=False),
        sa.Column("extracted_content", sa.Text(), nullable=False),
        sa.Column("relevance_score", sa.Float(), nullable=True),
        sa.Column("credibility_assessment", JSONType, nullable=True),
        sa.Column("accepted", sa.Boolean(), nullable=False),
        sa.Column("search_score", sa.Float(), nullable=True),
        sa.Column("source_metadata", JSONType, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["research_questions.id"],
            name=op.f("fk_research_sources_question_id_research_questions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["research_id"],
            ["research.id"],
            name=op.f("fk_research_sources_research_id_research"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_research_sources")),
        sa.UniqueConstraint("research_id", "url", name="uq_research_source_url"),
    )
    op.create_index(op.f("ix_research_sources_research_id"), "research_sources", ["research_id"], unique=False)
    op.create_index(op.f("ix_research_sources_domain"), "research_sources", ["domain"], unique=False)
    op.create_index("ix_research_sources_research_accepted", "research_sources", ["research_id", "accepted"], unique=False)

    op.create_table(
        "reports",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("research_id", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("subtitle", sa.Text(), nullable=False),
        sa.Column("executive_summary", sa.Text(), nullable=False),
        sa.Column("content", JSONType, nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("saved", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("word_count", sa.Integer(), nullable=False),
        sa.Column("reference_ids", JSONType, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["research_id"],
            ["research.id"],
            name=op.f("fk_reports_research_id_research"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reports")),
    )
    op.create_index(op.f("ix_reports_research_id"), "reports", ["research_id"], unique=True)
    op.create_index("ix_reports_saved_created", "reports", ["saved", "created_at"], unique=False)

    op.create_table(
        "report_sections",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("report_id", sa.String(length=40), nullable=False),
        sa.Column("section_key", sa.String(length=60), nullable=False),
        sa.Column("heading", sa.String(length=300), nullable=False),
        sa.Column("content", JSONType, nullable=False),
        sa.Column("bullets", JSONType, nullable=True),
        sa.Column("section_order", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["reports.id"],
            name=op.f("fk_report_sections_report_id_reports"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_report_sections")),
        sa.UniqueConstraint("report_id", "section_key", name="uq_report_section_key"),
    )
    op.create_index(op.f("ix_report_sections_report_id"), "report_sections", ["report_id"], unique=False)
    op.create_index("ix_report_sections_report_order", "report_sections", ["report_id", "section_order"], unique=False)

    op.create_table(
        "research_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("research_id", sa.String(length=40), nullable=False),
        sa.Column("event_type", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("stage", sa.String(length=40), nullable=True),
        sa.Column("progress", sa.Float(), nullable=False),
        sa.Column("payload", JSONType, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["research_id"],
            ["research.id"],
            name=op.f("fk_research_events_research_id_research"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_research_events")),
    )
    op.create_index("ix_research_events_research_id_id", "research_events", ["research_id", "id"], unique=False)


def downgrade() -> None:
    op.drop_table("research_events")
    op.drop_table("report_sections")
    op.drop_table("reports")
    op.drop_table("research_sources")
    op.drop_table("research_questions")
    op.drop_table("research")
