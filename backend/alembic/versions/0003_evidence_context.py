"""Evidence context fields: sample size, comparison group, methodology, location.

Revision ID: 0003_evidence_context
Revises: 0002_evidence
Create Date: 2026-12-29
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_evidence_context"
down_revision: str | None = "0002_evidence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("evidence_items") as batch:
        batch.add_column(sa.Column("sample_size", sa.String(length=200), nullable=True))
        batch.add_column(sa.Column("comparison_group", sa.Text(), nullable=True))
        batch.add_column(sa.Column("methodology", sa.Text(), nullable=True))
        batch.add_column(sa.Column("source_location", sa.String(length=200), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("evidence_items") as batch:
        batch.drop_column("source_location")
        batch.drop_column("methodology")
        batch.drop_column("comparison_group")
        batch.drop_column("sample_size")
