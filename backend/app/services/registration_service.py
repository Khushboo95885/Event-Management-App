import math
import re
import re
import secrets
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Event, Organization, TicketCategory
from app.repositories import event_repository as events
from app.repositories import registration_repository as repo
from app.schemas import PublicRegistrationInput, RegistrationFormInput, RegistrationSettingsInput, TicketCategoriesInput
from app.services.event_service import EventServiceError, _owned_event


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[0-9][0-9 .()-]{5,24}$")


def _form_version(db: Session, event_id: int, *, draft: bool):
    form = repo.ensure_form_draft(db, event_id)[0]
    versions = events.form_versions(db, form.id)
    version = next((item for item in versions if item.status == ("draft" if draft else "current")), None)
    if version is None and draft:
        version = repo.ensure_form_draft(db, event_id)[1]
    if version is None:
        raise EventServiceError(409, "Publish a registration form before publishing this event")
    db.commit()
    return version


def get_registration_form(db: Session, event_id: int, organization: Organization):
    _owned_event(db, event_id, organization)
    version = _form_version(db, event_id, draft=True)
    return repo.form_output(db, version)


def save_registration_form(db: Session, event_id: int, payload: RegistrationFormInput, organization: Organization):
    _owned_event(db, event_id, organization)
    try:
        _, version = repo.save_form_draft(db, event_id, payload)
    except IntegrityError as exc:
        db.rollback()
        raise EventServiceError(422, "The registration form could not be saved") from exc
    return repo.form_output(db, version)


def publish_registration_form(db: Session, event_id: int, organization: Organization):
    if events.lock_owned_event(db, event_id, organization.id) is None:
        raise EventServiceError(404, "Event not found")
    try:
        _, version = repo.publish_form_version(db, event_id)
    except ValueError as exc:
        db.rollback()
        raise EventServiceError(422, str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise EventServiceError(409, "The registration form changed concurrently; reload and try again") from exc
    return repo.form_output(db, version)


def get_ticket_categories(db: Session, event_id: int, organization: Organization):
    _owned_event(db, event_id, organization)
    return {"categories": repo.ticket_stats(db, event_id)}


def save_ticket_categories(db: Session, event_id: int, payload: TicketCategoriesInput, organization: Organization):
    if events.lock_owned_event(db, event_id, organization.id) is None:
        raise EventServiceError(404, "Event not found")
    try:
        repo.save_ticket_categories(db, event_id, payload)
    except ValueError as exc:
        db.rollback()
        raise EventServiceError(422, str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise EventServiceError(409, "Ticket category names must be unique") from exc
    return {"categories": repo.ticket_stats(db, event_id)}


def save_registration_settings(db: Session, event_id: int, payload: RegistrationSettingsInput, organization: Organization):
    event = events.lock_owned_event(db, event_id, organization.id)
    if event is None:
        raise EventServiceError(404, "Event not found")
    confirmed = repo.confirmed_registration_count(db, event_id)
    if payload.max_registrations is not None and payload.max_registrations < confirmed:
        raise EventServiceError(422, "Event capacity cannot be lower than confirmed registrations")
    if payload.registration_starts_at and payload.registration_starts_at >= event.starts_at:
        raise EventServiceError(422, "Registration must open before the event starts")
    if payload.registration_ends_at and payload.registration_ends_at > event.starts_at:
        raise EventServiceError(422, "Registration must close no later than the event start")
    event.registration_starts_at = payload.registration_starts_at
    event.registration_ends_at = payload.registration_ends_at
    event.max_registrations = payload.max_registrations
    db.commit()
    db.refresh(event)
    from app.services.event_service import event_out
    return event_out(event, confirmed)


def _registration_state(event: Event, confirmed_count: int, category_remaining: int, now: datetime):
    if event.status != "published":
        return False, "Registrations are not open for this event"
    starts = event.registration_starts_at
    ends = min(event.registration_ends_at or event.starts_at, event.starts_at)
    if starts and now < starts:
        return False, "Registration has not opened yet"
    if now >= ends:
        return False, "Registration is closed"
    if event.max_registrations is not None and confirmed_count >= event.max_registrations:
        return False, "This event has reached its registration limit"
    if category_remaining <= 0:
        return False, "No tickets are available"
    return True, ""


def public_event(db: Session, slug: str):
    event = events.event_by_slug(db, slug, published_only=True)
    if event is None:
        raise EventServiceError(404, "Published event not found")
    from app.services.event_service import _page_out, event_out
    page = _page_out(db, events.landing_page(db, event.id), event.id)
    current = None
    form = events.registration_form(db, event.id)
    if form:
        current = next((version for version in events.form_versions(db, form.id) if version.status == "current"), None)
    form_data = repo.form_output(db, current) if current else None
    categories = repo.ticket_stats(db, event.id, active_only=True)
    now = datetime.now(timezone.utc)
    confirmed = repo.confirmed_registration_count(db, event.id)
    is_open, reason = _registration_state(event, confirmed, sum(c["seats_remaining"] for c in categories), now)
    if is_open and event.max_registrations is not None:
        total_remaining = max(0, event.max_registrations - confirmed)
        for category in categories:
            category["seats_remaining"] = min(category["seats_remaining"], total_remaining)
        if total_remaining == 0:
            is_open, reason = False, "This event has reached its registration limit"
    for category in categories:
        category["available"] = is_open and category["seats_remaining"] > 0
    return {
        "event": event_out(event), "page": page, "registration_form": form_data,
        "ticket_categories": categories, "registration_open": is_open,
        "registration_closed_reason": reason,
    }


def _validate_answer(field, value, options):
    if value is None or value == "":
        if field.is_required:
            raise EventServiceError(422, f"{field.label} is required")
        return None
    if field.field_type in {"short_text", "long_text", "email", "phone", "dropdown", "radio", "date"}:
        if not isinstance(value, str):
            raise EventServiceError(422, f"{field.label} must be text")
        value = value.strip()
        if not value:
            if field.is_required:
                raise EventServiceError(422, f"{field.label} is required")
            return None
        max_length = 200 if field.field_key == "full_name" else 255 if field.field_type == "email" else 30 if field.field_type == "phone" else 10000 if field.field_type == "long_text" else 1000
        if len(value) > max_length:
            raise EventServiceError(422, f"{field.label} is too long")
        rules = field.validation_rules or {}
        if "min_length" in rules and len(value) < rules["min_length"] or "max_length" in rules and len(value) > rules["max_length"]:
            raise EventServiceError(422, f"{field.label} does not meet the allowed length")
        if field.field_type == "email" and not EMAIL_RE.fullmatch(value):
            raise EventServiceError(422, f"Enter a valid email address for {field.label}")
        if field.field_type == "phone" and (not PHONE_RE.fullmatch(value) or not 7 <= len(re.sub(r"\D", "", value)) <= 15):
            raise EventServiceError(422, f"Enter a valid phone number for {field.label}")
        if field.field_type == "date":
            try:
                datetime.strptime(value, "%Y-%m-%d")
            except ValueError as exc:
                raise EventServiceError(422, f"Enter a valid date for {field.label}") from exc
        if field.field_type in {"dropdown", "radio"} and value not in options:
            raise EventServiceError(422, f"Choose a valid option for {field.label}")
        return value
    if field.field_type == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise EventServiceError(422, f"Enter a valid number for {field.label}")
        rules = field.validation_rules or {}
        if "min" in rules and value < rules["min"] or "max" in rules and value > rules["max"]:
            raise EventServiceError(422, f"{field.label} is outside the allowed range")
        return value
    if field.field_type == "checkbox":
        if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
            raise EventServiceError(422, f"Choose valid options for {field.label}")
        selected = list(dict.fromkeys(value))
        if any(item not in options for item in selected):
            raise EventServiceError(422, f"Choose valid options for {field.label}")
        if field.is_required and not selected:
            raise EventServiceError(422, f"{field.label} is required")
        return selected
    raise EventServiceError(422, f"Unsupported registration field type: {field.field_type}")


def register_participant(db: Session, slug: str, payload: PublicRegistrationInput, key: UUID):
    event = events.lock_public_event(db, slug)
    if event is None:
        raise EventServiceError(404, "Published event not found")
    idempotency_key = key
    existing = repo.idempotent_registration(db, event.id, idempotency_key)
    if existing:
        db.commit()
        return _confirmation(existing, duplicate=True), None
    if event.status not in {"published", "closed"}:
        db.rollback()
        raise EventServiceError(404, "Published event not found")
    category = db.query(TicketCategory).filter(
        TicketCategory.id == payload.ticket_category_id, TicketCategory.event_id == event.id,
        TicketCategory.is_active.is_(True),
    ).with_for_update().first()
    if category is None:
        db.rollback()
        raise EventServiceError(422, "Choose an available ticket category")
    now = datetime.now(timezone.utc)
    total_count = repo.confirmed_registration_count(db, event.id)
    category_count = repo.confirmed_registration_count(db, event.id, category.id)
    is_open, reason = _registration_state(event, total_count, category.quantity - category_count, now)
    if not is_open:
        db.rollback()
        raise EventServiceError(409, reason)
    if category_count >= category.quantity:
        db.rollback()
        raise EventServiceError(409, "This ticket category is sold out")
    form = events.registration_form(db, event.id)
    version = next((item for item in events.form_versions(db, form.id) if item.status == "current"), None) if form else None
    if version is None:
        db.rollback()
        raise EventServiceError(409, "The registration form is not available")
    answers = []
    allowed_keys = set()
    for field, field_options in events.fields_for_version(db, version.id):
        allowed_keys.add(field.field_key)
        value = payload.answers.get(field.field_key)
        values = {option.value for option in field_options}
        normalized = _validate_answer(field, value, values)
        if normalized is not None:
            answers.append((field, normalized))
    if set(payload.answers) - allowed_keys:
        db.rollback()
        raise EventServiceError(422, "The submitted registration form is out of date. Reload the event page and try again")
    if event.max_registrations is not None and total_count >= event.max_registrations:
        db.rollback()
        raise EventServiceError(409, "This event has reached its registration limit")
    try:
        registration, outbox_id = repo.create_registration(
            db, event, category, version, answers, key=idempotency_key,
            code=f"EV-{secrets.token_hex(8).upper()}",
        )
    except IntegrityError as exc:
        db.rollback()
        existing = repo.idempotent_registration(db, event.id, idempotency_key)
        if existing:
            return _confirmation(existing, duplicate=True), None
        raise EventServiceError(409, "Registration conflicted with another update; please retry") from exc
    return _confirmation(registration, duplicate=False), outbox_id


def _confirmation(registration, *, duplicate: bool):
    return {"id": registration.id, "registration_code": registration.registration_code,
            "participant_name": registration.participant_name, "duplicate": duplicate,
            "created_at": registration.created_at.isoformat()}


def participant_list(db: Session, event_id: int, organization: Organization, *, search="", category_id=None, date_from=None, date_to=None, limit=100, offset=0):
    _owned_event(db, event_id, organization)
    total, rows = repo.participant_rows(db, event_id, search=search, category_id=category_id, date_from=date_from, date_to=date_to, limit=limit, offset=offset)
    answer_map = {}
    for answer, field in repo.registration_answers_for(db, [registration.id for registration, _category in rows]):
        answer_map.setdefault(answer.registration_id, []).append({"label": field.label, "field_key": field.field_key, "value": answer.value_json})
    output = []
    for registration, category in rows:
        output.append({"id": registration.id, "registration_code": registration.registration_code,
                       "participant_name": registration.participant_name, "participant_email": registration.participant_email,
                       "participant_phone": registration.participant_phone, "ticket_category_id": category.id,
                       "ticket_category": category.name, "created_at": registration.created_at.isoformat(), "answers": answer_map.get(registration.id, [])})
    return {"total": total, "limit": limit, "offset": offset, "participants": output}


def event_management(db: Session, event_id: int, organization: Organization):
    event = _owned_event(db, event_id, organization)
    stats = repo.ticket_stats(db, event_id)
    total = repo.confirmed_registration_count(db, event_id)
    remaining = max(0, event.max_registrations - total) if event.max_registrations is not None else None
    for category in stats:
        category["seats_remaining"] = min(category["seats_remaining"], remaining) if remaining is not None else category["seats_remaining"]
    return {"event_id": event.id, "event_name": event.name, "slug": event.slug, "status": event.status,
            "total_registrations": total, "max_registrations": event.max_registrations,
            "seats_remaining": remaining, "categories": stats}


def change_event_state(db: Session, event_id: int, organization: Organization, state: str):
    event = events.lock_owned_event(db, event_id, organization.id)
    if event is None:
        raise EventServiceError(404, "Event not found")
    if event.status in {"cancelled", "removed"} and state != event.status:
        raise EventServiceError(409, "Cancelled or removed events cannot change state")
    if state == "closed" and event.status not in {"published", "closed"}:
        raise EventServiceError(409, "Only a published event can close registrations")
    if state == "published":
        if event.status in {"cancelled", "removed"}:
            raise EventServiceError(409, "Cancelled or removed events cannot be published")
        page = events.landing_page(db, event.id)
        if page is None or not events.has_visible_section(db, page.id):
            raise EventServiceError(422, "Add and save at least one visible page section before publishing")
        form = events.registration_form(db, event.id)
        if form is None or not any(version.status == "current" for version in events.form_versions(db, form.id)):
            raise EventServiceError(422, "Publish the registration form before publishing this event")
        if not repo.ticket_stats(db, event.id, active_only=True):
            raise EventServiceError(422, "Add at least one active ticket category before publishing")
    event.status = state
    db.commit()
    db.refresh(event)
    return event
