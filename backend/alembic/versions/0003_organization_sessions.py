"""Add revocable, rotating organization refresh sessions.

Revision ID: 0003_organization_sessions
Revises: 0002_event_platform_schema
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_organization_sessions"
down_revision: Union[str, None] = "0002_event_platform_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "organization_sessions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("organization_id", sa.Integer(), nullable=False),
        sa.Column("refresh_token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_organization_sessions_org_expiry", "organization_sessions", ["organization_id", "expires_at"])
    op.create_index(
        "ix_organization_sessions_idle", "organization_sessions", ["last_activity_at"],
        postgresql_where=sa.text("revoked_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_organization_sessions_idle", table_name="organization_sessions")
    op.drop_index("ix_organization_sessions_org_expiry", table_name="organization_sessions")
    op.drop_table("organization_sessions")
