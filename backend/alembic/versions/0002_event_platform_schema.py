"""Add event pages, versioned forms, capacity and registration support.

Revision ID: 0002_event_platform_schema
Revises: 0001_create_organizations
"""
from pathlib import Path
from typing import Sequence, Union

from alembic import op
from sqlalchemy import inspect

revision: str = "0002_event_platform_schema"
down_revision: Union[str, None] = "0001_create_organizations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


VERSIONED_DDL = Path(__file__).with_suffix(".sql")


def _statements(script: str):
    """Split this migration's PostgreSQL DDL at statement-ending semicolons."""
    pending: list[str] = []
    in_dollar_quote = False
    for line in script.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        pending.append(line)
        if line.count("$$") % 2:
            in_dollar_quote = not in_dollar_quote
        if not in_dollar_quote and stripped.endswith(";"):
            yield "\n".join(pending).strip()
            pending.clear()
    if pending:
        raise RuntimeError("Versioned schema SQL ends with an incomplete statement")


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    expected_absent = {
        "platform_admins", "events", "event_images", "landing_pages",
        "landing_sections", "section_items", "registration_forms", "form_versions",
        "form_fields", "form_field_options", "ticket_categories", "registrations",
        "registration_answers", "registration_answer_files", "registration_check_ins",
        "notification_outbox", "event_moderation_actions",
    }
    present = expected_absent.intersection(inspector.get_table_names())
    if present:
        raise RuntimeError(
            "Refusing to overwrite pre-existing target tables: " + ", ".join(sorted(present))
        )

    organization_columns = {column["name"] for column in inspector.get_columns("organizations")}
    if "is_active" not in organization_columns:
        op.execute("ALTER TABLE organizations ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE")
    if "updated_at" not in organization_columns:
        op.execute(
            "ALTER TABLE organizations ADD COLUMN updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP"
        )
    op.execute("ALTER TABLE organizations ALTER COLUMN description SET DEFAULT ''")
    op.execute("ALTER TABLE organizations ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP")
    checks = {item.get("name") for item in inspector.get_check_constraints("organizations")}
    if "ck_organizations_email_normalized" not in checks:
        op.create_check_constraint(
            "ck_organizations_email_normalized",
            "organizations",
            "email = lower(btrim(email))",
        )

    ddl = VERSIONED_DDL.read_text(encoding="utf-8")
    for statement in _statements(ddl):
        op.execute(statement)


def downgrade() -> None:
    # Drop only tables introduced by this revision, in reverse FK order.
    for table_name in (
        "event_moderation_actions",
        "notification_outbox",
        "registration_check_ins",
        "registration_answer_files",
        "registration_answers",
        "registrations",
        "ticket_categories",
        "form_field_options",
        "form_fields",
        "form_versions",
        "registration_forms",
        "section_items",
        "landing_sections",
        "landing_pages",
        "event_images",
        "events",
        "platform_admins",
    ):
        op.drop_table(table_name)
    op.execute("DROP TRIGGER IF EXISTS trg_organizations_updated_at ON organizations")
    op.execute("DROP FUNCTION IF EXISTS event_platform_touch_updated_at()")
    op.drop_constraint("ck_organizations_email_normalized", "organizations", type_="check")
    op.drop_column("organizations", "updated_at")
    op.drop_column("organizations", "is_active")
    op.execute("ALTER TABLE organizations ALTER COLUMN created_at DROP DEFAULT")
