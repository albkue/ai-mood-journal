"""add analysis queue columns for postgres-backed worker (ADR-002)

Revision ID: 0002_analysis_queue
Revises: 0001_baseline
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002_analysis_queue"
down_revision: Union[str, None] = "0001_baseline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "journal_entries",
        sa.Column("analysis_attempts", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "journal_entries",
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "journal_entries",
        sa.Column("analysis_error", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "journal_entries",
        sa.Column("analysis_model_version", sa.String(length=128), nullable=True),
    )
    op.create_index(
        "ix_journal_entries_pending_queue",
        "journal_entries",
        ["next_attempt_at", "id"],
        unique=False,
        postgresql_where=sa.text("analysis_status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_index("ix_journal_entries_pending_queue", table_name="journal_entries")
    op.drop_column("journal_entries", "analysis_model_version")
    op.drop_column("journal_entries", "analysis_error")
    op.drop_column("journal_entries", "next_attempt_at")
    op.drop_column("journal_entries", "analysis_attempts")
