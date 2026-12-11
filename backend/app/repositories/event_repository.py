from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Event, EventImage, LandingPage, LandingSection, Organization, Registration, SectionItem, TicketCategory


def owned_event(db: Session, event_id: int, organization_id: int) -> Event | None:
    return db.query(Event).filter(Event.id == event_id, Event.organization_id == organization_id).first()


def event_by_slug(db: Session, slug: str, *, published_only: bool = False) -> Event | None:
    query = db.query(Event).filter(Event.slug == slug)
    if published_only:
        query = query.filter(Event.status.in_(("published", "closed")))
    return query.first()


def events_for_organization(db: Session, organization_id: int) -> list[Event]:
    return db.query(Event).filter(Event.organization_id == organization_id).order_by(Event.updated_at.desc(), Event.id.desc()).all()


def dashboard_totals(db: Session, organization_id: int, now):
    events = db.query(Event).filter(Event.organization_id == organization_id)
    return {
        "total_events": events.count(),
        "active_events": events.filter(Event.status == "published", Event.ends_at >= now).count(),
        "total_registrations": db.query(func.count(Registration.id)).join(Event, Event.id == Registration.event_id)
            .filter(Event.organization_id == organization_id, Registration.status == "confirmed").scalar() or 0,
    }


def dashboard_event_lists(db: Session, organization_id: int, now):
    base = db.query(Event).filter(Event.organization_id == organization_id)
    upcoming = base.filter(Event.starts_at >= now, Event.status.notin_(("cancelled", "removed"))).order_by(Event.starts_at.asc()).limit(8).all()
    past = base.filter(Event.starts_at < now, Event.status.notin_(("cancelled", "removed"))).order_by(Event.starts_at.desc()).limit(8).all()
    return upcoming, past


def registration_counts(db: Session, event_ids: list[int]) -> dict[int, int]:
    if not event_ids:
        return {}
    rows = db.query(Registration.event_id, func.count(Registration.id)).filter(
        Registration.event_id.in_(event_ids), Registration.status == "confirmed"
    ).group_by(Registration.event_id).all()
    return {event_id: count for event_id, count in rows}


def recent_registrations(db: Session, organization_id: int):
    return db.query(Registration, Event.id, Event.name).join(Event, Event.id == Registration.event_id).filter(
        Event.organization_id == organization_id, Registration.status == "confirmed"
    ).order_by(Registration.created_at.desc()).limit(8).all()


def landing_page(db: Session, event_id: int) -> LandingPage | None:
    return db.query(LandingPage).filter(LandingPage.event_id == event_id).first()


def landing_page_image_paths(db: Session, event_id: int) -> set[str]:
    return {path for (path,) in db.query(SectionItem.image_path).filter(
        SectionItem.event_id == event_id, SectionItem.image_path.isnot(None)
    ).all()}


def event_media_paths(db: Session, event_id: int) -> set[str]:
    event = db.query(Event.banner_path, Event.logo_path).filter(Event.id == event_id).first()
    paths = {path for path in event if path} if event else set()
    paths.update(path for (path,) in db.query(EventImage.storage_key).filter(EventImage.event_id == event_id).all())
    paths.update(landing_page_image_paths(db, event_id))
    return paths


def image_used_by_landing_page(db: Session, event_id: int, path: str) -> bool:
    return db.query(SectionItem.id).filter(SectionItem.event_id == event_id, SectionItem.image_path == path).first() is not None


def page_sections(db: Session, page_id: int, event_id: int):
    sections = db.query(LandingSection).filter(
        LandingSection.landing_page_id == page_id, LandingSection.event_id == event_id
    ).order_by(LandingSection.sort_order, LandingSection.id).all()
    section_ids = [section.id for section in sections]
    items = db.query(SectionItem).filter(
        SectionItem.section_id.in_(section_ids), SectionItem.event_id == event_id
    ).order_by(SectionItem.sort_order, SectionItem.id).all() if section_ids else []
    items_by_section = {}
    for item in items:
        items_by_section.setdefault(item.section_id, []).append(item)
    return [(section, items_by_section.get(section.id, [])) for section in sections]


def save_landing_page(db: Session, event_id: int, payload) -> LandingPage:
    page = landing_page(db, event_id)
    if page is None:
        page = LandingPage(event_id=event_id)
        db.add(page)
        db.flush()
    page.template_key = payload.template_key
    page.primary_color = payload.primary_color
    page.background_color = payload.background_color
    page.font_family = payload.font_family
    page.theme_config = payload.theme_config
    db.query(LandingSection).filter(LandingSection.landing_page_id == page.id, LandingSection.event_id == event_id).delete(synchronize_session=False)
    for section_index, section_input in enumerate(payload.sections):
        section = LandingSection(
            event_id=event_id, landing_page_id=page.id, section_type=section_input.section_type,
            heading=section_input.heading.strip(), body=section_input.body.strip(),
            sort_order=section_input.sort_order if section_input.sort_order else section_index,
            is_visible=section_input.is_visible,
        )
        db.add(section)
        db.flush()
        for item_index, item_input in enumerate(section_input.items):
            db.add(SectionItem(
                event_id=event_id, section_id=section.id, title=item_input.title.strip(),
                subtitle=item_input.subtitle.strip(), body=item_input.body.strip(), image_path=item_input.image_path,
                link_url=item_input.link_url, sort_order=item_input.sort_order if item_input.sort_order else item_index,
            ))
    db.commit()
    db.refresh(page)
    return page


def gallery_image(db: Session, event_id: int, image_id: int) -> EventImage | None:
    return db.query(EventImage).filter(EventImage.id == image_id, EventImage.event_id == event_id).first()


def has_visible_section(db: Session, page_id: int) -> bool:
    return db.query(LandingSection.id).filter(LandingSection.landing_page_id == page_id, LandingSection.is_visible.is_(True)).first() is not None


def insert_event(db: Session, event: Event) -> Event:
    db.add(event)
    db.flush()
    from app.repositories.registration_repository import initialize_event_registration
    initialize_event_registration(db, event.id)
    db.commit()
    db.refresh(event)
    return event


def commit_event(db: Session, event: Event) -> Event:
    db.commit()
    db.refresh(event)
    return event


def set_event_status(db: Session, event: Event, status: str) -> Event:
    event.status = status
    return commit_event(db, event)


def lock_owned_event(db: Session, event_id: int, organization_id: int) -> Event | None:
    return db.query(Event).filter(Event.id == event_id, Event.organization_id == organization_id).with_for_update().first()


def lock_public_event(db: Session, slug: str) -> Event | None:
    return db.query(Event).filter(Event.slug == slug).with_for_update().first()


def ticket_categories(db: Session, event_id: int, *, active_only: bool = False):
    query = db.query(TicketCategory).filter(TicketCategory.event_id == event_id)
    if active_only:
        query = query.filter(TicketCategory.is_active.is_(True))
    return query.order_by(TicketCategory.sort_order, TicketCategory.id).all()


def registration_form(db: Session, event_id: int):
    from app.models import RegistrationForm
    return db.query(RegistrationForm).filter(RegistrationForm.event_id == event_id).first()


def form_versions(db: Session, form_id: int):
    from app.models import FormVersion
    return db.query(FormVersion).filter(FormVersion.form_id == form_id).order_by(FormVersion.version_number.desc()).all()


def fields_for_version(db: Session, version_id: int):
    from app.models import FormField, FormFieldOption
    fields = db.query(FormField).filter(FormField.form_version_id == version_id).order_by(FormField.sort_order, FormField.id).all()
    field_ids = [field.id for field in fields]
    options = db.query(FormFieldOption).filter(FormFieldOption.field_id.in_(field_ids)).order_by(FormFieldOption.sort_order, FormFieldOption.id).all() if field_ids else []
    options_by_field = {}
    for option in options:
        options_by_field.setdefault(option.field_id, []).append(option)
    return [(field, options_by_field.get(field.id, [])) for field in fields]


def attach_event_media(db: Session, event: Event, placement: str, path: str):
    image = None
    if placement == "banner":
        old_path, event.banner_path = event.banner_path, path
    elif placement == "logo":
        old_path, event.logo_path = event.logo_path, path
    else:
        old_path = None
        image = EventImage(event_id=event.id, storage_key=path, alt_text="")
        db.add(image)
    db.commit()
    if image is not None:
        db.refresh(image)
    return old_path, image


def remove_gallery_image(db: Session, image: EventImage):
    path = image.storage_key
    db.delete(image)
    db.commit()
    return path
