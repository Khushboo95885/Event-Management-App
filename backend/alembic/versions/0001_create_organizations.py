"""Create the organization account table.

Revision ID: 0001_create_organizations
Revises:
"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import inspect
import sqlalchemy as sa

revision: str = "0001_create_organizations"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    if inspector.has_table("organizations"):
        # Older app versions called Base.metadata.create_all at startup. Adopt
        # that existing table instead of failing or replacing user data.
        columns = {column["name"] for column in inspector.get_columns("organizations")}
        required = {
            "id", "name", "email", "phone", "password_hash", "description",
            "logo_path", "created_at",
        }
        missing = required - columns
        if missing:
            raise RuntimeError(
                "Cannot adopt the existing organizations table; missing columns: "
                + ", ".join(sorted(missing))
            )

        indexes = inspector.get_indexes("organizations")
        constraints = inspector.get_unique_constraints("organizations")
        has_email_unique = any(
            index.get("unique") and index.get("column_names") == ["email"]
            for index in indexes
        ) or any(item.get("column_names") == ["email"] for item in constraints)
        if not has_email_unique:
            op.create_index("ix_organizations_email", "organizations", ["email"], unique=True)

        has_lower_email_unique = any(
            index.get("unique") and (
                index.get("name") == "uq_organizations_email_lower"
                or "lower(email)" in (index.get("expressions") or [])
            )
            for index in indexes
        )
        if not has_lower_email_unique:
            op.create_index(
                "uq_organizations_email_lower",
                "organizations",
                [sa.text("lower(email)")],
                unique=True,
            )
        return

    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=20), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("logo_path", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_organizations_email", "organizations", ["email"], unique=True)
    op.create_index(
        "uq_organizations_email_lower",
        "organizations",
        [sa.text("lower(email)")],
        unique=True,
    )


def downgrade() -> None:
    # This baseline may have adopted a table containing pre-migration data.
    # Keep it intact; dropping it is an explicit, separately backed-up action.
    pass
