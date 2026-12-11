import csv
import io
import json
import logging
from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Header, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_organization
from app.models import Organization
from app.schemas import DashboardOut, EventInput, EventMediaOut, EventOut, LandingPageInput, PublicRegistrationInput, RegistrationFormInput, RegistrationSettingsInput, TicketCategoriesInput
from app.services import event_service
from app.services import registration_service
from app.services.notification_service import send_registration_confirmation
from app.services.event_service import EventServiceError
from app.storage import MAX_EVENT_IMAGE_BYTES

router = APIRouter(prefix="/api", tags=["events"])
logger = logging.getLogger(__name__)


def _service_call(function, *args, **kwargs):
    try:
        return function(*args, **kwargs)
    except EventServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    return _service_call(event_service.dashboard, db, organization)


@router.get("/events", response_model=list[EventOut])
def list_events(organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    return _service_call(event_service.list_events, db, organization)


@router.post("/events", response_model=EventOut, status_code=status.HTTP_201_CREATED)
def create_event(payload: EventInput, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    return _service_call(event_service.create_event, db, payload, organization)


@router.get("/events/{event_id}", response_model=EventOut)
def get_event(event_id: int, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    return _service_call(event_service.get_event, db, event_id, organization)


@router.put("/events/{event_id}", response_model=EventOut)
def update_event(event_id: int, payload: EventInput, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    return _service_call(event_service.update_event, db, event_id, payload, organization)


@router.delete("/events/{event_id}")
def cancel_event(event_id: int, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    _service_call(event_service.cancel_event, db, event_id, organization)
    return {"status": "cancelled"}


@router.post("/events/{event_id}/publish", response_model=EventOut)
def publish_event(event_id: int, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    try:
        event = _service_call(registration_service.change_event_state, db, event_id, organization, "published")
        return EventOut.model_validate(event_service.event_out(event))
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Event publish failed (event_id=%s, organization_id=%s)", event_id, organization.id)
        try:
            db.rollback()
        except Exception:
            logger.exception("Rollback after event publish failure also failed (event_id=%s)", event_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Event publication failed unexpectedly. Check the API logs for the event publish traceback.",
        ) from exc


@router.get("/public/events/{slug}")
def public_event(slug: str, db: Session = Depends(get_db)):
    return _service_call(registration_service.public_event, db, slug)


@router.get("/events/{event_id}/registration-form")
def get_registration_form(event_id: int, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    return _service_call(registration_service.get_registration_form, db, event_id, organization)


@router.put("/events/{event_id}/registration-form")
def save_registration_form(event_id: int, payload: RegistrationFormInput, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    return _service_call(registration_service.save_registration_form, db, event_id, payload, organization)


@router.post("/events/{event_id}/registration-form/publish")
def publish_registration_form(event_id: int, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    return _service_call(registration_service.publish_registration_form, db, event_id, organization)


@router.get("/events/{event_id}/ticket-categories")
def get_ticket_categories(event_id: int, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    return _service_call(registration_service.get_ticket_categories, db, event_id, organization)


@router.put("/events/{event_id}/ticket-categories")
def save_ticket_categories(event_id: int, payload: TicketCategoriesInput, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    return _service_call(registration_service.save_ticket_categories, db, event_id, payload, organization)


@router.put("/events/{event_id}/registration-settings", response_model=EventOut)
def save_registration_settings(event_id: int, payload: RegistrationSettingsInput, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    return _service_call(registration_service.save_registration_settings, db, event_id, payload, organization)


@router.post("/public/events/{slug}/registrations", status_code=status.HTTP_201_CREATED)
def create_public_registration(
    slug: str, payload: PublicRegistrationInput, background_tasks: BackgroundTasks,
    idempotency_key: UUID = Header(alias="Idempotency-Key"), db: Session = Depends(get_db),
):
    try:
        result, outbox_id = _service_call(registration_service.register_participant, db, slug, payload, idempotency_key)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Public registration failed (event_slug=%s)", slug)
        try:
            db.rollback()
        except Exception:
            logger.exception("Rollback after public registration failure also failed (event_slug=%s)", slug)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration could not be completed because of a server error. Please retry; if this continues, contact the event organizer.",
        ) from exc
    if outbox_id is not None:
        background_tasks.add_task(send_registration_confirmation, outbox_id)
    return result


@router.get("/events/{event_id}/management")
def get_event_management(event_id: int, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    return _service_call(registration_service.event_management, db, event_id, organization)


@router.get("/events/{event_id}/participants")
def list_participants(
    event_id: int, search: str = Query(default="", max_length=200), ticket_category_id: int | None = Query(default=None, ge=1),
    date_from: date | None = None, date_to: date | None = None, limit: int = Query(default=100, ge=1, le=500), offset: int = Query(default=0, ge=0, le=1000000),
    organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db),
):
    if date_from and date_to and date_to < date_from:
        raise HTTPException(status_code=422, detail="End date must be on or after start date")
    return _service_call(registration_service.participant_list, db, event_id, organization, search=search, category_id=ticket_category_id, date_from=date_from, date_to=date_to, limit=limit, offset=offset)


def _csv_cell(value):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value or "")
    return f"'{text}" if text.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")) else text


@router.get("/events/{event_id}/participants.csv")
def export_participants(
    event_id: int, search: str = Query(default="", max_length=200), ticket_category_id: int | None = Query(default=None, ge=1),
    date_from: date | None = None, date_to: date | None = None,
    organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db),
):
    if date_from and date_to and date_to < date_from:
        raise HTTPException(status_code=422, detail="End date must be on or after start date")
    _service_call(registration_service.event_management, db, event_id, organization)
    results = []
    offset = 0
    while True:
        page = _service_call(registration_service.participant_list, db, event_id, organization, search=search, category_id=ticket_category_id, date_from=date_from, date_to=date_to, limit=500, offset=offset)
        results.extend(page["participants"])
        if len(results) >= page["total"] or not page["participants"]:
            break
        offset += len(page["participants"])
    answer_fields = {}
    for row in results:
        for answer in row["answers"]:
            answer_fields.setdefault(answer["field_key"], answer["label"])
    field_keys = list(answer_fields)
    header_labels = []
    seen_labels = set()
    for field_key in field_keys:
        label = answer_fields[field_key]
        header_labels.append(f"{label} ({field_key})" if label in seen_labels else label)
        seen_labels.add(label)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Registration ID", "Name", "Email", "Phone", "Ticket category", "Registered at", *[_csv_cell(label) for label in header_labels]])
    for row in results:
        values = {answer["field_key"]: answer["value"] for answer in row["answers"]}
        writer.writerow([_csv_cell(row["registration_code"]), _csv_cell(row["participant_name"]), _csv_cell(row["participant_email"]), _csv_cell(row["participant_phone"]), _csv_cell(row["ticket_category"]), _csv_cell(row["created_at"]), *[_csv_cell(values.get(key, "")) for key in field_keys]])
    filename = f"event-{event_id}-participants.csv"
    return StreamingResponse(iter([buffer.getvalue()]), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.post("/events/{event_id}/unpublish")
def unpublish_event(event_id: int, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    event = _service_call(registration_service.change_event_state, db, event_id, organization, "draft")
    return event_service.event_out(event)


@router.post("/events/{event_id}/close-registrations")
def close_registrations(event_id: int, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    event = _service_call(registration_service.change_event_state, db, event_id, organization, "closed")
    return event_service.event_out(event)


@router.post("/events/{event_id}/media", response_model=EventMediaOut)
async def upload_event_media(
    event_id: int,
    placement: Literal["banner", "logo", "gallery"] = Form(...),
    file: UploadFile = File(...),
    organization: Organization = Depends(get_current_organization),
    db: Session = Depends(get_db),
):
    return _service_call(event_service.upload_event_media, db, event_id, organization, placement, file, await file.read(MAX_EVENT_IMAGE_BYTES + 1))


@router.delete("/events/{event_id}/media/{image_id}")
def delete_gallery_image(event_id: int, image_id: int, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    _service_call(event_service.delete_gallery_image, db, event_id, image_id, organization)
    return {"status": "deleted"}


@router.post("/events/{event_id}/page-media")
async def upload_page_media(
    event_id: int,
    file: UploadFile = File(...),
    organization: Organization = Depends(get_current_organization),
    db: Session = Depends(get_db),
):
    return _service_call(event_service.upload_page_media, db, event_id, organization, file, await file.read(MAX_EVENT_IMAGE_BYTES + 1))


@router.get("/events/{event_id}/landing-page")
def get_landing_page(event_id: int, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    return _service_call(event_service.get_landing_page, db, event_id, organization)


@router.put("/events/{event_id}/landing-page")
def save_landing_page(event_id: int, payload: LandingPageInput, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    return _service_call(event_service.save_landing_page, db, event_id, payload, organization)
