"""Structured evaluation details: strengths, weaknesses, findings, dimensions and priorities.

Revision ID: 0004_evaluation_details
Revises: 0003_evidence_context
Create Date: 2026-12-30
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_evaluation_details"
down_revision: str | None = "0003_evidence_context"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    with op.batch_alter_table("report_evaluations") as batch:
        batch.add_column(sa.Column("strengths", JSONType, nullable=False, server_default="[]"))
        batch.add_column(sa.Column("weaknesses", JSONType, nullable=False, server_default="[]"))
        batch.add_column(sa.Column("findings", JSONType, nullable=False, server_default="{}"))
        batch.add_column(sa.Column("dimension_details", JSONType, nullable=False, server_default="[]"))
        batch.add_column(sa.Column("revision_priority", JSONType, nullable=False, server_default="[]"))


def downgrade() -> None:
    with op.batch_alter_table("report_evaluations") as batch:
        batch.drop_column("revision_priority")
        batch.drop_column("dimension_details")
        batch.drop_column("findings")
        batch.drop_column("weaknesses")
        batch.drop_column("strengths")
