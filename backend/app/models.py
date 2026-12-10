from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
    literal_column,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PostgreSQLUUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Organization(Base):
    __tablename__ = "organizations"
    __table_args__ = (
        Index("uq_organizations_email_lower", func.lower(literal_column("email")), unique=True),
        CheckConstraint("email = lower(btrim(email))", name="ck_organizations_email_normalized"),
    )

    # Keep the existing integer primary key so current JWT subject IDs and data
    # remain compatible. New high-volume domain tables use BIGINT identities.
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    logo_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now,
        server_default=func.now(), nullable=False,
    )


class OrganizationSession(Base):
    __tablename__ = "organization_sessions"
    __table_args__ = (
        Index("ix_organization_sessions_org_expiry", "organization_id", "expires_at"),
        Index("ix_organization_sessions_idle", "last_activity_at", postgresql_where=text("revoked_at IS NULL")),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    refresh_token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now(), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PlatformAdmin(Base):
    __tablename__ = "platform_admins"
    __table_args__ = (
        Index("uq_platform_admins_email_lower", func.lower(literal_column("email")), unique=True),
        CheckConstraint("email = lower(btrim(email))", name="ck_platform_admins_email_normalized"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'published', 'closed', 'cancelled', 'removed')", name="ck_events_status"),
        CheckConstraint("ends_at > starts_at", name="ck_events_time_order"),
        CheckConstraint(
            "registration_starts_at IS NULL OR registration_ends_at IS NULL OR registration_ends_at > registration_starts_at",
            name="ck_events_registration_window",
        ),
        CheckConstraint("max_registrations IS NULL OR max_registrations > 0", name="ck_events_max_registrations"),
        UniqueConstraint("id", "organization_id", name="uq_events_id_org"),
        Index("ix_events_organization_date", "organization_id", "starts_at"),
        Index("ix_events_status_start", "status", "starts_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="", server_default="", nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    event_timezone: Mapped[str] = mapped_column(String(64), default="UTC", server_default="UTC", nullable=False)
    is_online: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)
    venue: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    organizer_name: Mapped[str] = mapped_column(String(120), default="", server_default="", nullable=False)
    contact_email: Mapped[str] = mapped_column(String(255), default="", server_default="", nullable=False)
    contact_phone: Mapped[str] = mapped_column(String(30), default="", server_default="", nullable=False)
    banner_path: Mapped[str | None] = mapped_column(String(500))
    logo_path: Mapped[str | None] = mapped_column(String(500))
    promo_video_url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="draft", server_default="draft", nullable=False)
    registration_starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    registration_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    max_registrations: Mapped[int | None] = mapped_column(Integer)
    moderation_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, server_default=func.now(), nullable=False
    )


class EventImage(Base):
    __tablename__ = "event_images"
    __table_args__ = (Index("ix_event_images_order", "event_id", "sort_order", "id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    alt_text: Mapped[str] = mapped_column(String(250), default="", server_default="", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())


class LandingPage(Base):
    __tablename__ = "landing_pages"
    __table_args__ = (
        UniqueConstraint("id", "event_id", name="uq_landing_pages_id_event"),
        CheckConstraint("jsonb_typeof(theme_config) = 'object'", name="ck_landing_pages_theme_object"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), unique=True, nullable=False)
    template_key: Mapped[str] = mapped_column(String(40), default="classic", server_default="classic", nullable=False)
    primary_color: Mapped[str] = mapped_column(String(20), default="#0972d3", server_default="#0972d3", nullable=False)
    background_color: Mapped[str] = mapped_column(String(20), default="#ffffff", server_default="#ffffff", nullable=False)
    font_family: Mapped[str] = mapped_column(String(80), default="Inter, sans-serif", server_default="Inter, sans-serif", nullable=False)
    theme_config: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, server_default=func.now(), nullable=False
    )


class LandingSection(Base):
    __tablename__ = "landing_sections"
    __table_args__ = (
        ForeignKeyConstraint(["landing_page_id", "event_id"], ["landing_pages.id", "landing_pages.event_id"], ondelete="CASCADE"),
        UniqueConstraint("id", "event_id", name="uq_landing_sections_id_event"),
        CheckConstraint("section_type IN ('about', 'highlights', 'schedule', 'speakers', 'sponsors', 'venue', 'faq', 'contact')", name="ck_landing_sections_type"),
        Index("ix_landing_sections_order", "landing_page_id", "sort_order", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    event_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    landing_page_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    section_type: Mapped[str] = mapped_column(String(30), nullable=False)
    heading: Mapped[str] = mapped_column(String(200), default="", server_default="", nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    is_visible: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, server_default=func.now(), nullable=False
    )


class SectionItem(Base):
    __tablename__ = "section_items"
    __table_args__ = (
        ForeignKeyConstraint(["section_id", "event_id"], ["landing_sections.id", "landing_sections.event_id"], ondelete="CASCADE"),
        Index("ix_section_items_order", "section_id", "sort_order", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    event_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    section_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    title: Mapped[str] = mapped_column(String(200), default="", server_default="", nullable=False)
    subtitle: Mapped[str] = mapped_column(String(200), default="", server_default="", nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    image_path: Mapped[str | None] = mapped_column(String(500))
    link_url: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, server_default=func.now(), nullable=False
    )


class RegistrationForm(Base):
    __tablename__ = "registration_forms"
    __table_args__ = (UniqueConstraint("id", "event_id", name="uq_registration_forms_id_event"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, server_default=func.now(), nullable=False
    )


class FormVersion(Base):
    __tablename__ = "form_versions"
    __table_args__ = (
        ForeignKeyConstraint(["form_id", "event_id"], ["registration_forms.id", "registration_forms.event_id"], ondelete="CASCADE"),
        UniqueConstraint("form_id", "version_number", name="uq_form_versions_number"),
        UniqueConstraint("form_id", "id", name="uq_form_versions_form_id"),
        UniqueConstraint("event_id", "id", name="uq_form_versions_event_id"),
        CheckConstraint("version_number > 0", name="ck_form_versions_number"),
        CheckConstraint("status IN ('draft', 'current', 'retired')", name="ck_form_versions_status"),
        CheckConstraint("(status = 'draft' AND published_at IS NULL) OR (status <> 'draft' AND published_at IS NOT NULL)", name="ck_form_versions_published"),
        Index("uq_form_one_current_version", "form_id", unique=True, postgresql_where=text("status = 'current'")),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    event_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    form_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="draft", server_default="draft", nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())


class FormField(Base):
    __tablename__ = "form_fields"
    __table_args__ = (
        ForeignKeyConstraint(["event_id", "form_version_id"], ["form_versions.event_id", "form_versions.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["form_id", "form_version_id"], ["form_versions.form_id", "form_versions.id"], ondelete="CASCADE"),
        UniqueConstraint("form_version_id", "field_key", name="uq_form_fields_version_key"),
        UniqueConstraint("id", "form_version_id", name="uq_form_fields_id_version"),
        CheckConstraint("field_type IN ('short_text', 'long_text', 'email', 'phone', 'number', 'dropdown', 'radio', 'checkbox', 'date', 'file')", name="ck_form_fields_type"),
        CheckConstraint("jsonb_typeof(validation_rules) = 'object'", name="ck_form_fields_rules_object"),
        Index("ix_form_fields_order", "form_version_id", "sort_order", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    event_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    form_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    form_version_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    label: Mapped[str] = mapped_column(String(150), nullable=False)
    field_key: Mapped[str] = mapped_column(String(80), nullable=False)
    field_type: Mapped[str] = mapped_column(String(20), nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    placeholder: Mapped[str] = mapped_column(String(200), default="", server_default="", nullable=False)
    validation_rules: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())


class FormFieldOption(Base):
    __tablename__ = "form_field_options"
    __table_args__ = (
        UniqueConstraint("field_id", "value", name="uq_form_field_options_value"),
        Index("ix_form_options_order", "field_id", "sort_order", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    field_id: Mapped[int] = mapped_column(ForeignKey("form_fields.id", ondelete="CASCADE"), nullable=False)
    label: Mapped[str] = mapped_column(String(150), nullable=False)
    value: Mapped[str] = mapped_column(String(150), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)


class TicketCategory(Base):
    __tablename__ = "ticket_categories"
    __table_args__ = (
        UniqueConstraint("event_id", "name", name="uq_ticket_categories_event_name"),
        UniqueConstraint("event_id", "id", name="uq_ticket_categories_event_id"),
        CheckConstraint("quantity >= 0", name="ck_ticket_categories_quantity"),
        Index("ix_ticket_categories_order", "event_id", "sort_order", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, server_default=func.now(), nullable=False
    )


class Registration(Base):
    __tablename__ = "registrations"
    __table_args__ = (
        ForeignKeyConstraint(["event_id", "ticket_category_id"], ["ticket_categories.event_id", "ticket_categories.id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(["event_id", "form_version_id"], ["form_versions.event_id", "form_versions.id"], ondelete="RESTRICT"),
        UniqueConstraint("event_id", "id", name="uq_registrations_event_id"),
        UniqueConstraint("id", "form_version_id", name="uq_registrations_id_version"),
        UniqueConstraint("event_id", "request_idempotency_key", name="uq_registrations_request_key"),
        CheckConstraint("status IN ('confirmed', 'cancelled')", name="ck_registrations_status"),
        CheckConstraint("(status = 'confirmed' AND cancelled_at IS NULL) OR (status = 'cancelled' AND cancelled_at IS NOT NULL)", name="ck_registrations_cancelled"),
        Index("ix_registrations_event_created", "event_id", "created_at"),
        Index("ix_registrations_category_status", "ticket_category_id", "status"),
        Index("ix_registrations_event_email", "event_id", func.lower(literal_column("participant_email"))),
        Index("ix_registrations_event_name", "event_id", func.lower(literal_column("participant_name"))),
        Index("ix_registrations_event_phone", "event_id", "participant_phone"),
        Index("ix_registrations_confirmed_event", "event_id", postgresql_where=text("status = 'confirmed'")),
        Index("ix_registrations_confirmed_category", "ticket_category_id", postgresql_where=text("status = 'confirmed'")),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="RESTRICT"), nullable=False)
    ticket_category_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    form_version_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    request_idempotency_key: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    registration_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    qr_token_hash: Mapped[bytes | None] = mapped_column(LargeBinary, unique=True)
    participant_name: Mapped[str] = mapped_column(String(200), default="", server_default="", nullable=False)
    participant_email: Mapped[str] = mapped_column(String(255), default="", server_default="", nullable=False)
    participant_phone: Mapped[str] = mapped_column(String(30), default="", server_default="", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="confirmed", server_default="confirmed", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RegistrationAnswer(Base):
    __tablename__ = "registration_answers"
    __table_args__ = (
        ForeignKeyConstraint(["registration_id", "form_version_id"], ["registrations.id", "registrations.form_version_id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["field_id", "form_version_id"], ["form_fields.id", "form_fields.form_version_id"], ondelete="RESTRICT"),
        UniqueConstraint("registration_id", "field_id", name="uq_registration_answers_registration_field"),
        Index("ix_registration_answers_field", "field_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    registration_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    form_version_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    field_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    value_json: Mapped[dict | list | str | int | float | bool] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())


class RegistrationAnswerFile(Base):
    __tablename__ = "registration_answer_files"
    __table_args__ = (
        CheckConstraint("byte_size >= 0", name="ck_answer_files_size"),
        CheckConstraint("octet_length(sha256) = 32", name="ck_answer_files_sha256_length"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    answer_id: Mapped[int] = mapped_column(ForeignKey("registration_answers.id", ondelete="CASCADE"), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    byte_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())


class RegistrationCheckIn(Base):
    __tablename__ = "registration_check_ins"
    __table_args__ = (
        ForeignKeyConstraint(["event_id", "registration_id"], ["registrations.event_id", "registrations.id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(["event_id", "checked_in_by_organization_id"], ["events.id", "events.organization_id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(["checked_in_by_platform_admin_id"], ["platform_admins.id"], ondelete="RESTRICT"),
        UniqueConstraint("registration_id", name="uq_registration_check_ins_registration"),
        CheckConstraint("method IN ('qr', 'manual')", name="ck_registration_check_ins_method"),
        CheckConstraint(
            "(checked_in_by_organization_id IS NULL) <> (checked_in_by_platform_admin_id IS NULL)",
            name="ck_registration_check_ins_actor",
        ),
        Index("ix_check_ins_event_time", "event_id", "checked_in_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    event_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    registration_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    checked_in_by_organization_id: Mapped[int | None] = mapped_column(Integer)
    checked_in_by_platform_admin_id: Mapped[int | None] = mapped_column(BigInteger)
    method: Mapped[str] = mapped_column(String(12), default="qr", server_default="qr", nullable=False)
    checked_in_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())


class NotificationOutbox(Base):
    __tablename__ = "notification_outbox"
    __table_args__ = (
        CheckConstraint("status IN ('queued', 'sending', 'sent', 'failed')", name="ck_notification_outbox_status"),
        CheckConstraint("attempt_count >= 0", name="ck_notification_outbox_attempt_count"),
        CheckConstraint("jsonb_typeof(payload) = 'object'", name="ck_notification_outbox_payload_object"),
        Index("ix_notification_outbox_ready", "available_at", "id", postgresql_where=text("status IN ('queued', 'failed')")),
        Index("ix_notification_outbox_expired_lease", "locked_until", "id", postgresql_where=text("status = 'sending'")),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    registration_id: Mapped[int] = mapped_column(ForeignKey("registrations.id", ondelete="RESTRICT"), nullable=False)
    notification_type: Mapped[str] = mapped_column(String(32), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    recipient_email: Mapped[str] = mapped_column(String(255), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="queued", server_default="queued", nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())


class EventModerationAction(Base):
    __tablename__ = "event_moderation_actions"
    __table_args__ = (
        CheckConstraint("action IN ('remove', 'restore', 'close')", name="ck_event_moderation_actions_action"),
        Index("ix_moderation_event_time", "event_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="RESTRICT"), nullable=False)
    platform_admin_id: Mapped[int] = mapped_column(ForeignKey("platform_admins.id", ondelete="RESTRICT"), nullable=False)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=func.now())
