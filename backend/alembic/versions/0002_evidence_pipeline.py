"""Evidence pipeline, source verification, claims and report evaluation.

Revision ID: 0002_evidence
Revises: 0001_initial
Create Date: 2026-12-27
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_evidence"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    with op.batch_alter_table("research_sources") as batch:
        batch.add_column(sa.Column("verification_status", sa.String(length=24), nullable=False, server_default="pending"))
        batch.add_column(sa.Column("verification", JSONType, nullable=True))
        batch.add_column(sa.Column("evaluation_criteria", JSONType, nullable=True))

    with op.batch_alter_table("research_questions") as batch:
        batch.add_column(sa.Column("coverage_status", sa.String(length=30), nullable=True))
        batch.add_column(sa.Column("coverage", JSONType, nullable=True))

    with op.batch_alter_table("reports") as batch:
        batch.add_column(sa.Column("evaluation", JSONType, nullable=True))
        batch.add_column(sa.Column("revision_count", sa.Integer(), nullable=False, server_default="0"))

    op.create_table(
        "evidence_items",
        sa.Column("id", sa.String(length=48), nullable=False),
        sa.Column("research_id", sa.String(length=40), nullable=False),
        sa.Column("source_id", sa.String(length=48), nullable=False),
        sa.Column("research_question_id", sa.String(length=48), nullable=True),
        sa.Column("claim", sa.Text(), nullable=False),
        sa.Column("supporting_text", sa.Text(), nullable=False),
        sa.Column("evidence_type", sa.String(length=30), nullable=False),
        sa.Column("numerical_value", sa.String(length=80), nullable=True),
        sa.Column("unit", sa.String(length=80), nullable=True),
        sa.Column("population_or_sample", sa.Text(), nullable=True),
        sa.Column("publication_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("limitations", sa.Text(), nullable=False),
        sa.Column("confidence", sa.String(length=20), nullable=False),
        sa.Column("verified", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["research_id"], ["research.id"], name=op.f("fk_evidence_items_research_id_research"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["research_sources.id"], name=op.f("fk_evidence_items_source_id_research_sources"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["research_question_id"], ["research_questions.id"], name=op.f("fk_evidence_items_research_question_id_research_questions"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_evidence_items")),
    )
    op.create_index(op.f("ix_evidence_items_research_id"), "evidence_items", ["research_id"], unique=False)
    op.create_index(op.f("ix_evidence_items_source_id"), "evidence_items", ["source_id"], unique=False)
    op.create_index(op.f("ix_evidence_items_research_question_id"), "evidence_items", ["research_question_id"], unique=False)
    op.create_index("ix_evidence_research_source", "evidence_items", ["research_id", "source_id"], unique=False)

    op.create_table(
        "research_findings",
        sa.Column("id", sa.String(length=48), nullable=False),
        sa.Column("research_id", sa.String(length=40), nullable=False),
        sa.Column("research_question_id", sa.String(length=48), nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("evidence_ids", JSONType, nullable=False),
        sa.Column("source_ids", JSONType, nullable=False),
        sa.Column("question_ids", JSONType, nullable=False),
        sa.Column("confidence", sa.String(length=20), nullable=False),
        sa.Column("limitations", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["research_id"], ["research.id"], name=op.f("fk_research_findings_research_id_research"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["research_question_id"], ["research_questions.id"], name=op.f("fk_research_findings_research_question_id_research_questions"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_research_findings")),
    )
    op.create_index(op.f("ix_research_findings_research_id"), "research_findings", ["research_id"], unique=False)

    op.create_table(
        "research_claims",
        sa.Column("id", sa.String(length=48), nullable=False),
        sa.Column("research_id", sa.String(length=40), nullable=False),
        sa.Column("claim_text", sa.Text(), nullable=False),
        sa.Column("evidence_ids", JSONType, nullable=False),
        sa.Column("source_ids", JSONType, nullable=False),
        sa.Column("confidence", sa.String(length=20), nullable=False),
        sa.Column("verification_status", sa.String(length=20), nullable=False),
        sa.Column("question_id", sa.String(length=48), nullable=True),
        sa.Column("limitations", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["research_id"], ["research.id"], name=op.f("fk_research_claims_research_id_research"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_research_claims")),
    )
    op.create_index(op.f("ix_research_claims_research_id"), "research_claims", ["research_id"], unique=False)

    op.create_table(
        "report_evaluations",
        sa.Column("id", sa.String(length=48), nullable=False),
        sa.Column("report_id", sa.String(length=40), nullable=False),
        sa.Column("research_id", sa.String(length=40), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("scores", JSONType, nullable=False),
        sa.Column("identified_issues", JSONType, nullable=False),
        sa.Column("improvement_suggestions", JSONType, nullable=False),
        sa.Column("critical_failures", JSONType, nullable=False),
        sa.Column("deterministic_checks", JSONType, nullable=False),
        sa.Column("evaluator", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["report_id"], ["reports.id"], name=op.f("fk_report_evaluations_report_id_reports"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["research_id"], ["research.id"], name=op.f("fk_report_evaluations_research_id_research"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_report_evaluations")),
    )
    op.create_index(op.f("ix_report_evaluations_report_id"), "report_evaluations", ["report_id"], unique=False)
    op.create_index(op.f("ix_report_evaluations_research_id"), "report_evaluations", ["research_id"], unique=False)
    op.create_index("ix_report_evaluations_report_attempt", "report_evaluations", ["report_id", "attempt"], unique=False)


def downgrade() -> None:
    op.drop_table("report_evaluations")
    op.drop_table("research_claims")
    op.drop_table("research_findings")
    op.drop_table("evidence_items")
    with op.batch_alter_table("reports") as batch:
        batch.drop_column("revision_count")
        batch.drop_column("evaluation")
    with op.batch_alter_table("research_questions") as batch:
        batch.drop_column("coverage")
        batch.drop_column("coverage_status")
    with op.batch_alter_table("research_sources") as batch:
        batch.drop_column("evaluation_criteria")
        batch.drop_column("verification")
        batch.drop_column("verification_status")
