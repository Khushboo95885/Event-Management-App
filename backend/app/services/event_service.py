import re
import secrets
from datetime import datetime, timezone
from typing import Literal
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Event, Organization
from app.repositories import event_repository as repo
from app.schemas import EventInput, LandingPageInput
from app.storage import delete_event_image, save_event_image

UTC = timezone.utc


class EventServiceError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def event_out(event: Event, registration_count: int = 0) -> dict:
    zone = ZoneInfo(event.event_timezone)
    starts, ends = event.starts_at.astimezone(zone), event.ends_at.astimezone(zone)
    return {
        "id": event.id, "name": event.name, "slug": event.slug, "description": event.description,
        "category": event.category, "event_date": starts.date().isoformat(),
        "start_time": starts.strftime("%H:%M"), "end_time": ends.strftime("%H:%M"),
        "event_timezone": event.event_timezone, "is_online": event.is_online, "venue": event.venue,
        "organizer_name": event.organizer_name, "contact_email": event.contact_email,
        "contact_phone": event.contact_phone, "banner_path": event.banner_path, "logo_path": event.logo_path,
        "promo_video_url": event.promo_video_url, "status": event.status,
        "registration_starts_at": event.registration_starts_at.isoformat() if event.registration_starts_at else None,
        "registration_ends_at": event.registration_ends_at.isoformat() if event.registration_ends_at else None,
        "max_registrations": event.max_registrations,
        "created_at": event.created_at.isoformat(), "registration_count": registration_count,
    }


def _event_instants(payload: EventInput):
    zone = ZoneInfo(payload.event_timezone)
    local_values = [datetime.combine(payload.event_date, payload.start_time), datetime.combine(payload.event_date, payload.end_time)]
    localized = [value.replace(tzinfo=zone, fold=0) for value in local_values]
    for naive, value in zip(local_values, localized):
        if value.astimezone(UTC).astimezone(zone).replace(tzinfo=None) != value.replace(tzinfo=None):
            raise EventServiceError(422, "The selected local time does not exist in this time zone")
        alternate = naive.replace(tzinfo=zone, fold=1)
        if value.utcoffset() != alternate.utcoffset() and alternate.astimezone(UTC).astimezone(zone).replace(tzinfo=None) == naive:
            raise EventServiceError(422, "The selected local time occurs twice in this time zone; choose a different time")
    local_start, local_end = localized
    start_utc, end_utc = local_start.astimezone(UTC), local_end.astimezone(UTC)
    if end_utc <= start_utc:
        raise EventServiceError(422, "End time must be later than start time")
    return start_utc, end_utc


def _validate_registration_window(event_start: datetime, registration_start: datetime | None, registration_end: datetime | None):
    if registration_start and registration_start >= event_start:
        raise EventServiceError(422, "Registration must open before the event starts")
    if registration_end and registration_end > event_start:
        raise EventServiceError(422, "Registration must close no later than the event start")


def _owned_event(db: Session, event_id: int, organization: Organization) -> Event:
    event = repo.owned_event(db, event_id, organization.id)
    if event is None:
        raise EventServiceError(404, "Event not found")
    return event


def _page_out(db: Session, page, event_id: int) -> dict:
    if page is None:
        return {"id": None, "event_id": event_id, "template_key": "classic", "primary_color": "#0972d3",
                "background_color": "#ffffff", "font_family": "Inter, sans-serif", "theme_config": {}, "sections": []}
    sections = []
    for section, items in repo.page_sections(db, page.id, event_id):
        sections.append({"id": section.id, "section_type": section.section_type, "heading": section.heading,
                         "body": section.body, "sort_order": section.sort_order, "is_visible": section.is_visible,
                         "items": [{"id": item.id, "title": item.title, "subtitle": item.subtitle, "body": item.body,
                                    "image_path": item.image_path, "link_url": item.link_url, "sort_order": item.sort_order}
                                   for item in items]})
    return {"id": page.id, "event_id": page.event_id, "template_key": page.template_key,
            "primary_color": page.primary_color, "background_color": page.background_color,
            "font_family": page.font_family, "theme_config": page.theme_config or {}, "sections": sections}


def dashboard(db: Session, organization: Organization) -> dict:
    now = datetime.now(UTC)
    totals = repo.dashboard_totals(db, organization.id, now)
    upcoming, past = repo.dashboard_event_lists(db, organization.id, now)
    counts = repo.registration_counts(db, [item.id for item in upcoming + past])
    recent = repo.recent_registrations(db, organization.id)
    return {
        "stats": totals,
        "upcoming_events": [event_out(event, counts.get(event.id, 0)) for event in upcoming],
        "past_events": [event_out(event, counts.get(event.id, 0)) for event in past],
        "recent_registrations": [{"id": reg.id, "event_id": event_id, "event_name": name,
                                  "registration_code": reg.registration_code, "participant_name": reg.participant_name,
                                  "participant_email": reg.participant_email, "created_at": reg.created_at.isoformat()}
                                 for reg, event_id, name in recent],
    }


def list_events(db: Session, organization: Organization) -> list[dict]:
    events = repo.events_for_organization(db, organization.id)
    counts = repo.registration_counts(db, [event.id for event in events])
    return [event_out(event, counts.get(event.id, 0)) for event in events]


def get_event(db: Session, event_id: int, organization: Organization) -> dict:
    event = _owned_event(db, event_id, organization)
    return event_out(event, repo.registration_counts(db, [event.id]).get(event.id, 0))


def _new_slug(db: Session, name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:150].strip("-") or "event"
    if repo.event_by_slug(db, base) is None:
        return base
    return f"{base[:140]}-{secrets.token_hex(4)}"


def create_event(db: Session, payload: EventInput, organization: Organization) -> dict:
    if payload.event_date < datetime.now(ZoneInfo(payload.event_timezone)).date():
        raise EventServiceError(422, "Event date cannot be in the past")
    starts_at, ends_at = _event_instants(payload)
    _validate_registration_window(starts_at, payload.registration_starts_at, payload.registration_ends_at)
    event = Event(organization_id=organization.id, name=payload.name, slug=_new_slug(db, payload.name),
                  description=payload.description, category=payload.category, starts_at=starts_at, ends_at=ends_at,
                  event_timezone=payload.event_timezone, is_online=payload.is_online, venue=payload.venue,
                  organizer_name=payload.organizer_name, contact_email=payload.contact_email,
                  contact_phone=payload.contact_phone, promo_video_url=payload.promo_video_url or None, status="draft",
                  registration_starts_at=payload.registration_starts_at, registration_ends_at=payload.registration_ends_at,
                  max_registrations=payload.max_registrations)
    try:
        repo.insert_event(db, event)
    except IntegrityError as exc:
        db.rollback()
        raise EventServiceError(409, "An event with this public URL already exists") from exc
    return event_out(event)


def update_event(db: Session, event_id: int, payload: EventInput, organization: Organization) -> dict:
    event = repo.lock_owned_event(db, event_id, organization.id)
    if event is None:
        raise EventServiceError(404, "Event not found")
    starts_at, ends_at = _event_instants(payload)
    _validate_registration_window(starts_at, payload.registration_starts_at, payload.registration_ends_at)
    confirmed = repo.registration_counts(db, [event.id]).get(event.id, 0)
    if payload.max_registrations is not None and payload.max_registrations < confirmed:
        raise EventServiceError(422, "Event capacity cannot be lower than confirmed registrations")
    for name in ("name", "description", "category", "event_timezone", "is_online", "venue", "organizer_name", "contact_email", "contact_phone"):
        setattr(event, name, getattr(payload, name))
    event.starts_at, event.ends_at, event.promo_video_url = starts_at, ends_at, payload.promo_video_url or None
    event.registration_starts_at = payload.registration_starts_at
    event.registration_ends_at = payload.registration_ends_at
    event.max_registrations = payload.max_registrations
    repo.commit_event(db, event)
    return event_out(event, repo.registration_counts(db, [event.id]).get(event.id, 0))


def cancel_event(db: Session, event_id: int, organization: Organization):
    event = repo.lock_owned_event(db, event_id, organization.id)
    if event is None:
        raise EventServiceError(404, "Event not found")
    event.status = "cancelled"
    repo.commit_event(db, event)


def publish_event(db: Session, event_id: int, organization: Organization) -> dict:
    event = _owned_event(db, event_id, organization)
    page = repo.landing_page(db, event.id)
    if page is None or not repo.has_visible_section(db, page.id):
        raise EventServiceError(422, "Add and save at least one visible page section before publishing")
    if event.status in {"cancelled", "removed"}:
        raise EventServiceError(409, "Cancelled or removed events cannot be published")
    event = repo.set_event_status(db, event, "published")
    return event_out(event, repo.registration_counts(db, [event.id]).get(event.id, 0))


def public_event(db: Session, slug: str) -> dict:
    event = repo.event_by_slug(db, slug, published_only=True)
    if event is None:
        raise EventServiceError(404, "Published event not found")
    return {"event": event_out(event), "page": _page_out(db, repo.landing_page(db, event.id), event.id)}


def upload_event_media(db: Session, event_id: int, organization: Organization, placement: Literal["banner", "logo", "gallery"], upload, contents: bytes) -> dict:
    event = _owned_event(db, event_id, organization)
    path = save_event_image(upload, contents)
    try:
        old_path, image = repo.attach_event_media(db, event, placement, path)
    except Exception:
        db.rollback()
        delete_event_image(path)
        raise
    if old_path and old_path not in repo.event_media_paths(db, event.id):
        delete_event_image(old_path)
    return {"path": path, "placement": placement, "image_id": image.id if image else None}


def delete_gallery_image(db: Session, event_id: int, image_id: int, organization: Organization):
    _owned_event(db, event_id, organization)
    image = repo.gallery_image(db, event_id, image_id)
    if image is None:
        raise EventServiceError(404, "Image not found")
    if repo.image_used_by_landing_page(db, event_id, image.storage_key):
        raise EventServiceError(409, "Remove this image from the landing page before deleting it")
    path = repo.remove_gallery_image(db, image)
    delete_event_image(path)


def upload_page_media(db: Session, event_id: int, organization: Organization, upload, contents: bytes):
    event = _owned_event(db, event_id, organization)
    path = save_event_image(upload, contents)
    try:
        _, image = repo.attach_event_media(db, event, "gallery", path)
    except Exception:
        db.rollback()
        delete_event_image(path)
        raise
    return {"path": path, "image_id": image.id}


def get_landing_page(db: Session, event_id: int, organization: Organization):
    _owned_event(db, event_id, organization)
    return _page_out(db, repo.landing_page(db, event_id), event_id)


def save_landing_page(db: Session, event_id: int, payload: LandingPageInput, organization: Organization):
    _owned_event(db, event_id, organization)
    allowed_media = repo.event_media_paths(db, event_id)
    if any(item.image_path and item.image_path not in allowed_media for section in payload.sections for item in section.items):
        raise EventServiceError(422, "Landing page images must first be uploaded to this event")
    old_media = repo.landing_page_image_paths(db, event_id)
    try:
        page = repo.save_landing_page(db, event_id, payload)
    except IntegrityError as exc:
        db.rollback()
        raise EventServiceError(422, "The landing page could not be saved") from exc
    retained_media = {item.image_path for section in payload.sections for item in section.items if item.image_path}
    for path in old_media - retained_media:
        if path not in repo.event_media_paths(db, event_id):
            delete_event_image(path)
    return _page_out(db, page, event_id)
