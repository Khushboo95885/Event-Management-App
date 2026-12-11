import re
from datetime import date, datetime, time
from typing import Any, Literal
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
    registration_starts_at: datetime | None = None
    registration_ends_at: datetime | None = None
    max_registrations: int | None = Field(default=None, ge=1, le=1000000)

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
        if self.end_time <= self.start_time:
            raise ValueError("End time must be later than start time on the event date")
        if any(value is not None and value.utcoffset() is None for value in (self.registration_starts_at, self.registration_ends_at)):
            raise ValueError("Registration dates must include a time zone offset")
        if self.registration_starts_at and self.registration_ends_at and self.registration_ends_at <= self.registration_starts_at:
            raise ValueError("Registration end must be later than registration start")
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
    registration_starts_at: datetime | None = None
    registration_ends_at: datetime | None = None
    max_registrations: int | None = None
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

    @field_validator("image_path")
    @classmethod
    def validate_image_path(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not re.fullmatch(r"/uploads/events/[a-f0-9]{32}\.(?:png|jpg|webp)", value):
            raise ValueError("Choose an image uploaded for this event")
        return value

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

    @field_validator("font_family")
    @classmethod
    def validate_font_family(cls, value: str) -> str:
        allowed = {"Inter, sans-serif", "Arial, sans-serif", "Georgia, serif"}
        if value not in allowed:
            raise ValueError("Choose a supported page font")
        return value


class EventMediaOut(BaseModel):
    path: str
    placement: Literal["banner", "logo", "gallery"]
    image_id: int | None = None


class FormOptionInput(BaseModel):
    label: str = Field(min_length=1, max_length=150)
    value: str = Field(min_length=1, max_length=150)

    @field_validator("label", "value")
    @classmethod
    def trim_option(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Option labels and values cannot be blank")
        return cleaned


class FormFieldInput(BaseModel):
    label: str = Field(min_length=1, max_length=150)
    field_key: str = Field(min_length=1, max_length=80, pattern=r"^[a-z][a-z0-9_]*$")
    field_type: Literal["short_text", "long_text", "email", "phone", "number", "dropdown", "radio", "checkbox", "date"]
    is_required: bool = False
    sort_order: int = Field(default=0, ge=0, le=1000)
    placeholder: str = Field(default="", max_length=200)
    validation_rules: dict[str, Any] = Field(default_factory=dict)
    options: list[FormOptionInput] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def validate_options(self):
        if not self.label.strip():
            raise ValueError("Enter a field label")
        if self.field_type in {"dropdown", "radio", "checkbox"} and not self.options:
            raise ValueError("Dropdown, radio, and checkbox fields need at least one option")
        if self.field_type not in {"dropdown", "radio", "checkbox"} and self.options:
            raise ValueError("Options are only allowed for dropdown, radio, and checkbox fields")
        values = [option.value.casefold() for option in self.options]
        if len(values) != len(set(values)):
            raise ValueError("Each field option value must be unique")
        allowed_rules = {"min", "max"} if self.field_type == "number" else {"min_length", "max_length"} if self.field_type in {"short_text", "long_text"} else set()
        if set(self.validation_rules) - allowed_rules:
            raise ValueError("This field contains an unsupported validation rule")
        for key, value in self.validation_rules.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{key} must be a number")
            if key.endswith("length") and (not isinstance(value, int) or value < 0 or value > 10000):
                raise ValueError(f"{key} must be a whole number between 0 and 10000")
        minimum, maximum = self.validation_rules.get("min"), self.validation_rules.get("max")
        if minimum is not None and maximum is not None and minimum > maximum:
            raise ValueError("Minimum must not exceed maximum")
        min_length, max_length = self.validation_rules.get("min_length"), self.validation_rules.get("max_length")
        if min_length is not None and max_length is not None and min_length > max_length:
            raise ValueError("Minimum length must not exceed maximum length")
        return self


class RegistrationFormInput(BaseModel):
    fields: list[FormFieldInput] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def validate_keys(self):
        keys = [field.field_key for field in self.fields]
        if len(keys) != len(set(keys)):
            raise ValueError("Each registration field must have a unique key")
        name_field = next((field for field in self.fields if field.field_key == "full_name"), None)
        if name_field is None or not name_field.is_required:
            raise ValueError("Keep the required Full name field so organizers can identify participants")
        if name_field.field_type != "short_text":
            raise ValueError("Full name must use the short text field type")
        name_rules = name_field.validation_rules
        if name_rules.get("min_length", 0) > 200 or name_rules.get("max_length", 200) > 200:
            raise ValueError("Full name validation cannot exceed 200 characters")
        if not any(field.field_type == "email" and field.is_required for field in self.fields):
            raise ValueError("Keep at least one required email field for registration confirmations")
        return self


class TicketCategoryInput(BaseModel):
    id: int | None = Field(default=None, ge=1)
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=2000)
    quantity: int = Field(ge=0, le=1000000)
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0, le=1000)

    @field_validator("name", "description")
    @classmethod
    def trim_category_text(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def nonblank_name(self):
        if not self.name:
            raise ValueError("Enter a ticket category name")
        return self


class TicketCategoriesInput(BaseModel):
    categories: list[TicketCategoryInput] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def unique_names(self):
        names = [category.name.casefold() for category in self.categories]
        ids = [category.id for category in self.categories if category.id is not None]
        if len(names) != len(set(names)) or len(ids) != len(set(ids)):
            raise ValueError("Ticket category names and IDs must be unique")
        if not any(category.is_active for category in self.categories):
            raise ValueError("Keep at least one active ticket category")
        return self


class RegistrationSettingsInput(BaseModel):
    registration_starts_at: datetime | None = None
    registration_ends_at: datetime | None = None
    max_registrations: int | None = Field(default=None, ge=1, le=1000000)

    @model_validator(mode="after")
    def validate_window(self):
        values = (self.registration_starts_at, self.registration_ends_at)
        if any(value is not None and value.utcoffset() is None for value in values):
            raise ValueError("Registration dates must include a time zone offset")
        if all(values) and self.registration_ends_at <= self.registration_starts_at:
            raise ValueError("Registration end must be later than registration start")
        return self


class PublicRegistrationInput(BaseModel):
    ticket_category_id: int = Field(ge=1)
    answers: dict[str, Any] = Field(default_factory=dict, max_length=50)


class ParticipantFilter(BaseModel):
    search: str = Field(default="", max_length=200)
    ticket_category_id: int | None = Field(default=None, ge=1)
    date_from: date | None = None
    date_to: date | None = None
    limit: int = Field(default=100, ge=1, le=500)
    offset: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def valid_date_range(self):
        if self.date_from and self.date_to and self.date_to < self.date_from:
            raise ValueError("End date must be on or after start date")
        return self
