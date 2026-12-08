"""data hardening: NOT NULL, FK cascade, (user_id, created_at) index, timestamptz, JSONB, refresh_tokens

Revision ID: 0003_data_hardening
Revises: 0002_analysis_queue
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0003_data_hardening"
down_revision: Union[str, None] = "0002_analysis_queue"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Backfill nullable defaults before enforcing NOT NULL
    op.execute("UPDATE users SET created_at = NOW() WHERE created_at IS NULL")
    op.execute("UPDATE journal_entries SET title = '' WHERE title IS NULL")
    op.execute("UPDATE journal_entries SET analysis_status = 'pending' WHERE analysis_status IS NULL")
    op.execute("UPDATE journal_entries SET created_at = NOW() WHERE created_at IS NULL")
    op.execute("UPDATE journal_entries SET updated_at = NOW() WHERE updated_at IS NULL")

    # Harden users table
    op.alter_column("users", "email", existing_type=sa.String(), nullable=False)
    op.alter_column("users", "username", existing_type=sa.String(), nullable=False)
    op.alter_column("users", "hashed_password", existing_type=sa.String(), nullable=False)
    op.alter_column(
        "users",
        "created_at",
        existing_type=sa.DateTime(),
        type_=sa.DateTime(timezone=True),
        nullable=False,
        postgresql_using="created_at AT TIME ZONE 'UTC'",
    )

    # Harden journal_entries table
    op.alter_column("journal_entries", "user_id", existing_type=sa.Integer(), nullable=False)
    op.alter_column("journal_entries", "title", existing_type=sa.String(), nullable=False, server_default="")
    op.alter_column("journal_entries", "content", existing_type=sa.Text(), nullable=False)
    op.alter_column(
        "journal_entries",
        "analysis_status",
        existing_type=sa.String(),
        nullable=False,
        server_default="pending",
    )
    op.alter_column(
        "journal_entries",
        "emotion_distribution",
        existing_type=sa.JSON(),
        type_=postgresql.JSONB(astext_type=sa.Text()),
        postgresql_using="emotion_distribution::jsonb",
    )
    op.alter_column(
        "journal_entries",
        "topics_distribution",
        existing_type=sa.JSON(),
        type_=postgresql.JSONB(astext_type=sa.Text()),
        postgresql_using="topics_distribution::jsonb",
    )
    op.alter_column(
        "journal_entries",
        "created_at",
        existing_type=sa.DateTime(),
        type_=sa.DateTime(timezone=True),
        nullable=False,
        postgresql_using="created_at AT TIME ZONE 'UTC'",
    )
    op.alter_column(
        "journal_entries",
        "updated_at",
        existing_type=sa.DateTime(),
        type_=sa.DateTime(timezone=True),
        nullable=False,
        postgresql_using="updated_at AT TIME ZONE 'UTC'",
    )

    # Replace FK with ON DELETE CASCADE
    op.drop_constraint("journal_entries_user_id_fkey", "journal_entries", type_="foreignkey")
    op.create_foreign_key(
        "journal_entries_user_id_fkey",
        "journal_entries",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )

    # Composite index for user timeline queries
    op.create_index(
        "ix_journal_entries_user_created",
        "journal_entries",
        ["user_id", "created_at"],
        unique=False,
    )

    # Refresh token revocation table (jti)
    op.create_table(
        "refresh_tokens",
        sa.Column("jti", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("jti"),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_refresh_tokens_user_id", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")

    op.drop_index("ix_journal_entries_user_created", table_name="journal_entries")

    op.drop_constraint("journal_entries_user_id_fkey", "journal_entries", type_="foreignkey")
    op.create_foreign_key(
        "journal_entries_user_id_fkey",
        "journal_entries",
        "users",
        ["user_id"],
        ["id"],
    )

    op.alter_column(
        "journal_entries",
        "updated_at",
        existing_type=sa.DateTime(timezone=True),
        type_=sa.DateTime(),
        nullable=True,
        postgresql_using="updated_at AT TIME ZONE 'UTC'",
    )
    op.alter_column(
        "journal_entries",
        "created_at",
        existing_type=sa.DateTime(timezone=True),
        type_=sa.DateTime(),
        nullable=True,
        postgresql_using="created_at AT TIME ZONE 'UTC'",
    )
    op.alter_column(
        "journal_entries",
        "topics_distribution",
        existing_type=postgresql.JSONB(astext_type=sa.Text()),
        type_=sa.JSON(),
        postgresql_using="topics_distribution::json",
    )
    op.alter_column(
        "journal_entries",
        "emotion_distribution",
        existing_type=postgresql.JSONB(astext_type=sa.Text()),
        type_=sa.JSON(),
        postgresql_using="emotion_distribution::json",
    )
    op.alter_column("journal_entries", "analysis_status", existing_type=sa.String(), nullable=True, server_default=None)
    op.alter_column("journal_entries", "content", existing_type=sa.Text(), nullable=True)
    op.alter_column("journal_entries", "title", existing_type=sa.String(), nullable=True, server_default=None)
    op.alter_column("journal_entries", "user_id", existing_type=sa.Integer(), nullable=True)

    op.alter_column(
        "users",
        "created_at",
        existing_type=sa.DateTime(timezone=True),
        type_=sa.DateTime(),
        nullable=True,
        postgresql_using="created_at AT TIME ZONE 'UTC'",
    )
    op.alter_column("users", "hashed_password", existing_type=sa.String(), nullable=True)
    op.alter_column("users", "username", existing_type=sa.String(), nullable=True)
    op.alter_column("users", "email", existing_type=sa.String(), nullable=True)
