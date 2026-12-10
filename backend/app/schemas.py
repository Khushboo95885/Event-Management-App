import re
from datetime import date, datetime, time
from typing import Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator, model_validator

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(value: str) -> str:
    cleaned = value.strip().lower()
    if not EMAIL_PATTERN.fullmatch(cleaned):
        raise ValueError("Enter a valid email address")
    return cleaned


class OrganizationOut(BaseModel):
    id: int
    name: str
    email: str
    phone: str
    description: str
    logo_url: str | None
    idle_timeout_minutes: int
    idle_warning_minutes: int
    session_heartbeat_minutes: int


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    access_token_expires_in: int
    refresh_token_expires_in_days: int
    organization: OrganizationOut


class LoginRequest(BaseModel):
    email: str
    password: str = Field(min_length=1)

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return normalize_email(value)


class RegisterInput(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str
    phone: str
    password: str = Field(min_length=8, max_length=72)
    description: str = Field(default="", max_length=1000)

    @field_validator("name", "description")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        if len(value) < 2:
            raise ValueError("Enter the organization name")
        return value

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return normalize_email(value)

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str) -> str:
        cleaned = value.replace(" ", "").replace("-", "")
        if not re.fullmatch(r"\+?[0-9]{7,15}", cleaned):
            raise ValueError("Enter a valid phone number")
        return cleaned

    @field_validator("password")
    @classmethod
    def password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be 72 bytes or fewer")
        return value


class EventInput(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=20000)
    category: str = Field(default="", max_length=80)
    event_date: date
    start_time: time
    end_time: time
    event_timezone: str = Field(default="Asia/Kolkata", min_length=1, max_length=64)
    is_online: bool = False
    venue: str = Field(default="", max_length=2000)
    organizer_name: str = Field(default="", max_length=120)
    contact_email: str = Field(default="", max_length=255)
    contact_phone: str = Field(default="", max_length=30)
    promo_video_url: str | None = Field(default=None, max_length=2000)

    @field_validator("name", "description", "category", "venue", "organizer_name", "contact_phone")
    @classmethod
    def trim_event_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("event_timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Choose a valid IANA time zone") from exc
        return value

    @field_validator("contact_email")
    @classmethod
    def validate_contact_email(cls, value: str) -> str:
        if not value.strip():
            return ""
        return normalize_email(value)

    @field_validator("promo_video_url")
    @classmethod
    def validate_promo_video_url(cls, value: str | None) -> str | None:
        if not value:
            return None
        parsed = urlsplit(value.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Promotional video URL must start with http:// or https://")
        return value.strip()

    @model_validator(mode="after")
    def validate_event_times(self):
        today_in_event_zone = datetime.now(ZoneInfo(self.event_timezone)).date()
        if self.event_date < today_in_event_zone:
            raise ValueError("Event date cannot be in the past")
        if self.end_time <= self.start_time:
            raise ValueError("End time must be later than start time on the event date")
        return self


class EventOut(BaseModel):
    id: int
    name: str
    slug: str
    description: str
    category: str
    event_date: str
    start_time: str
    end_time: str
    event_timezone: str
    is_online: bool
    venue: str
    organizer_name: str
    contact_email: str
    contact_phone: str
    banner_path: str | None
    logo_path: str | None
    promo_video_url: str | None
    status: str
    created_at: str
    registration_count: int = 0


class DashboardStats(BaseModel):
    total_events: int
    active_events: int
    total_registrations: int


class RecentRegistrationOut(BaseModel):
    id: int
    event_id: int
    event_name: str
    registration_code: str
    participant_name: str
    participant_email: str
    created_at: str


class DashboardOut(BaseModel):
    stats: DashboardStats
    upcoming_events: list[EventOut]
    past_events: list[EventOut]
    recent_registrations: list[RecentRegistrationOut]


class SectionItemInput(BaseModel):
    title: str = Field(default="", max_length=200)
    subtitle: str = Field(default="", max_length=200)
    body: str = Field(default="", max_length=12000)
    image_path: str | None = Field(default=None, max_length=500)
    link_url: str | None = Field(default=None, max_length=2000)
    sort_order: int = Field(default=0, ge=0)

    @field_validator("link_url")
    @classmethod
    def validate_link_url(cls, value: str | None) -> str | None:
        if not value:
            return None
        parsed = urlsplit(value.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Item link must start with http:// or https://")
        return value.strip()


class LandingSectionInput(BaseModel):
    section_type: Literal["about", "highlights", "schedule", "speakers", "sponsors", "venue", "faq", "contact"]
    heading: str = Field(default="", max_length=200)
    body: str = Field(default="", max_length=12000)
    sort_order: int = Field(default=0, ge=0)
    is_visible: bool = True
    items: list[SectionItemInput] = Field(default_factory=list, max_length=100)


class LandingPageInput(BaseModel):
    template_key: Literal["classic", "modern"] = "classic"
    primary_color: str = Field(default="#0972d3", pattern=r"^#[0-9a-fA-F]{6}$")
    background_color: str = Field(default="#ffffff", pattern=r"^#[0-9a-fA-F]{6}$")
    font_family: str = Field(default="Inter, sans-serif", max_length=80)
    theme_config: dict = Field(default_factory=dict)
    sections: list[LandingSectionInput] = Field(default_factory=list, max_length=30)


class EventMediaOut(BaseModel):
    path: str
    placement: Literal["banner", "logo", "gallery"]
    image_id: int | None = None
