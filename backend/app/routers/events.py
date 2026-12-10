from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_organization
from app.models import Organization
from app.schemas import DashboardOut, EventInput, EventMediaOut, EventOut, LandingPageInput
from app.services import event_service
from app.services.event_service import EventServiceError

router = APIRouter(prefix="/api", tags=["events"])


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
    return _service_call(event_service.publish_event, db, event_id, organization)


@router.get("/public/events/{slug}")
def public_event(slug: str, db: Session = Depends(get_db)):
    return _service_call(event_service.public_event, db, slug)


@router.post("/events/{event_id}/media", response_model=EventMediaOut)
async def upload_event_media(
    event_id: int,
    placement: Literal["banner", "logo", "gallery"] = Form(...),
    file: UploadFile = File(...),
    organization: Organization = Depends(get_current_organization),
    db: Session = Depends(get_db),
):
    return _service_call(event_service.upload_event_media, db, event_id, organization, placement, file, await file.read())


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
    return _service_call(event_service.upload_page_media, db, event_id, organization, file, await file.read())


@router.get("/events/{event_id}/landing-page")
def get_landing_page(event_id: int, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    return _service_call(event_service.get_landing_page, db, event_id, organization)


@router.put("/events/{event_id}/landing-page")
def save_landing_page(event_id: int, payload: LandingPageInput, organization: Organization = Depends(get_current_organization), db: Session = Depends(get_db)):
    return _service_call(event_service.save_landing_page, db, event_id, payload, organization)
