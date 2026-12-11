from datetime import datetime, time, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    Event, FormField, FormFieldOption, FormVersion, NotificationOutbox, Registration,
    RegistrationAnswer, RegistrationForm, TicketCategory,
)
from app.repositories.event_repository import fields_for_version


def ensure_form_draft(db: Session, event_id: int):
    form = db.query(RegistrationForm).filter(RegistrationForm.event_id == event_id).with_for_update().first()
    if form is None:
        form = RegistrationForm(event_id=event_id)
        db.add(form)
        db.flush()
    versions = db.query(FormVersion).filter(FormVersion.form_id == form.id).order_by(FormVersion.version_number.desc()).all()
    draft = next((version for version in versions if version.status == "draft"), None)
    if draft:
        return form, draft
    version = FormVersion(form_id=form.id, event_id=event_id, version_number=(versions[0].version_number + 1 if versions else 1), status="draft")
    db.add(version)
    db.flush()
    current = next((item for item in versions if item.status == "current"), None)
    if current:
        for field in db.query(FormField).filter(FormField.form_version_id == current.id).order_by(FormField.sort_order, FormField.id):
            db.flush()
            cloned = FormField(
                event_id=event_id, form_id=form.id, form_version_id=version.id, label=field.label,
                field_key=field.field_key, field_type=field.field_type, is_required=field.is_required,
                sort_order=field.sort_order, placeholder=field.placeholder, validation_rules=dict(field.validation_rules or {}),
            )
            db.add(cloned)
            db.flush()
            for option in db.query(FormFieldOption).filter(FormFieldOption.field_id == field.id).order_by(FormFieldOption.sort_order, FormFieldOption.id):
                db.add(FormFieldOption(field_id=cloned.id, label=option.label, value=option.value, sort_order=option.sort_order))
    else:
        db.add_all([
            FormField(event_id=event_id, form_id=form.id, form_version_id=version.id, label="Full name", field_key="full_name", field_type="short_text", is_required=True, sort_order=0),
            FormField(event_id=event_id, form_id=form.id, form_version_id=version.id, label="Email", field_key="email", field_type="email", is_required=True, sort_order=1),
        ])
    db.flush()
    return form, version


def initialize_event_registration(db: Session, event_id: int):
    ensure_form_draft(db, event_id)
    if not db.query(TicketCategory.id).filter(TicketCategory.event_id == event_id).first():
        db.add(TicketCategory(event_id=event_id, name="General", description="Free general admission", quantity=100, is_active=True, sort_order=0))
    db.flush()


def save_form_draft(db: Session, event_id: int, payload):
    form, version = ensure_form_draft(db, event_id)
    db.query(FormField).filter(FormField.form_version_id == version.id).delete(synchronize_session=False)
    for i, item in enumerate(payload.fields):
        field = FormField(
            event_id=event_id, form_id=form.id, form_version_id=version.id, label=item.label.strip(),
            field_key=item.field_key, field_type=item.field_type, is_required=item.is_required,
            sort_order=item.sort_order if item.sort_order else i, placeholder=item.placeholder.strip(),
            validation_rules=item.validation_rules,
        )
        db.add(field)
        db.flush()
        for j, option in enumerate(item.options):
            db.add(FormFieldOption(field_id=field.id, label=option.label, value=option.value, sort_order=j))
    db.commit()
    return form, version


def publish_form_version(db: Session, event_id: int):
    form, draft = ensure_form_draft(db, event_id)
    if not db.query(FormField.id).filter(FormField.form_version_id == draft.id).first():
        raise ValueError("Add at least one field before publishing the registration form")
    now = datetime.now(timezone.utc)
    db.query(FormVersion).filter(FormVersion.form_id == form.id, FormVersion.status == "current").update(
        {FormVersion.status: "retired"}, synchronize_session=False
    )
    draft.status = "current"
    draft.published_at = now
    db.commit()
    db.refresh(draft)
    return form, draft


def form_output(db: Session, version: FormVersion):
    fields = []
    for field, options in fields_for_version(db, version.id):
        fields.append({
            "id": field.id, "label": field.label, "field_key": field.field_key, "field_type": field.field_type,
            "is_required": field.is_required, "sort_order": field.sort_order, "placeholder": field.placeholder,
            "validation_rules": field.validation_rules or {},
            "options": [{"id": option.id, "label": option.label, "value": option.value, "sort_order": option.sort_order} for option in options],
        })
    return {"id": version.id, "version_number": version.version_number, "status": version.status, "fields": fields}


def save_ticket_categories(db: Session, event_id: int, payload):
    current = {item.id: item for item in db.query(TicketCategory).filter(TicketCategory.event_id == event_id).with_for_update().all()}
    counts = dict(db.query(Registration.ticket_category_id, func.count(Registration.id)).filter(
        Registration.event_id == event_id, Registration.status == "confirmed"
    ).group_by(Registration.ticket_category_id).all())
    retained = set()
    for index, item in enumerate(payload.categories):
        category = current.get(item.id) if item.id is not None else None
        if item.id is not None and category is None:
            raise ValueError("A ticket category does not belong to this event")
        if category is None:
            category = TicketCategory(event_id=event_id, name=item.name, description=item.description, quantity=item.quantity, is_active=item.is_active, sort_order=item.sort_order or index)
            db.add(category)
            db.flush()
        else:
            if item.quantity < counts.get(category.id, 0):
                raise ValueError(f"{category.name} capacity cannot be lower than its confirmed registrations")
            category.name, category.description, category.quantity = item.name, item.description, item.quantity
            category.is_active, category.sort_order = item.is_active, item.sort_order or index
        retained.add(category.id)
    for category_id, category in current.items():
        if category_id not in retained:
            category.is_active = False
    db.commit()
    return db.query(TicketCategory).filter(TicketCategory.event_id == event_id).order_by(TicketCategory.sort_order, TicketCategory.id).all()


def ticket_stats(db: Session, event_id: int, *, active_only: bool = False):
    categories = db.query(TicketCategory).filter(TicketCategory.event_id == event_id)
    if active_only:
        categories = categories.filter(TicketCategory.is_active.is_(True))
    rows = categories.order_by(TicketCategory.sort_order, TicketCategory.id).all()
    count_rows = db.query(Registration.ticket_category_id, func.count(Registration.id)).filter(
        Registration.event_id == event_id, Registration.status == "confirmed"
    ).group_by(Registration.ticket_category_id).all()
    counts = dict(count_rows)
    return [{"id": c.id, "name": c.name, "description": c.description, "quantity": c.quantity,
             "is_active": c.is_active, "sort_order": c.sort_order, "registered": counts.get(c.id, 0),
             "seats_remaining": max(0, c.quantity - counts.get(c.id, 0))} for c in rows]


def confirmed_registration_count(db: Session, event_id: int, category_id: int | None = None) -> int:
    query = db.query(func.count(Registration.id)).filter(Registration.event_id == event_id, Registration.status == "confirmed")
    if category_id is not None:
        query = query.filter(Registration.ticket_category_id == category_id)
    return query.scalar() or 0


def create_registration(db: Session, event: Event, category: TicketCategory, version: FormVersion, answers: list[tuple[FormField, object]], *, key, code: str):
    registration = Registration(
        event_id=event.id, ticket_category_id=category.id, form_version_id=version.id,
        request_idempotency_key=key, registration_code=code,
        participant_name=next((str(value) for field, value in answers if field.field_key in {"name", "full_name"}), ""),
        participant_email=next((str(value).lower() for field, value in answers if field.field_type == "email"), ""),
        participant_phone=next((str(value) for field, value in answers if field.field_type == "phone"), ""),
    )
    db.add(registration)
    db.flush()
    for field, value in answers:
        db.add(RegistrationAnswer(registration_id=registration.id, form_version_id=version.id, field_id=field.id, value_json=value))
    outbox = NotificationOutbox(
        registration_id=registration.id, notification_type="registration_confirmation",
        idempotency_key=f"registration-confirmation:{registration.id}", recipient_email=registration.participant_email,
        payload={"registration_code": code, "event_name": event.name, "event_date": event.starts_at.isoformat(), "ticket_category": category.name},
    )
    db.add(outbox)
    db.commit()
    db.refresh(registration)
    db.refresh(outbox)
    return registration, outbox.id


def idempotent_registration(db: Session, event_id: int, key):
    return db.query(Registration).filter(Registration.event_id == event_id, Registration.request_idempotency_key == key).first()


def registration_by_slug_key(db: Session, slug: str, key):
    return db.query(Registration).join(Event, Event.id == Registration.event_id).filter(Event.slug == slug, Registration.request_idempotency_key == key).first()


def participant_rows(db: Session, event_id: int, *, search: str = "", category_id: int | None = None, date_from=None, date_to=None, limit=100, offset=0):
    query = db.query(Registration, TicketCategory).join(TicketCategory, TicketCategory.id == Registration.ticket_category_id).filter(
        Registration.event_id == event_id, Registration.status == "confirmed"
    )
    if search:
        pattern = f"%{search.strip().lower()}%"
        query = query.filter(or_(func.lower(Registration.participant_name).like(pattern), func.lower(Registration.participant_email).like(pattern), Registration.participant_phone.like(f"%{search.strip()}%")))
    if category_id is not None:
        query = query.filter(Registration.ticket_category_id == category_id)
    if date_from:
        query = query.filter(Registration.created_at >= datetime.combine(date_from, time.min, tzinfo=timezone.utc))
    if date_to:
        query = query.filter(Registration.created_at < datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=timezone.utc))
    total = query.count()
    rows = query.order_by(Registration.created_at.desc(), Registration.id.desc()).offset(offset).limit(limit).all()
    return total, rows


def registration_answers(db: Session, registration_id: int):
    return db.query(RegistrationAnswer, FormField).join(
        FormField, FormField.id == RegistrationAnswer.field_id
    ).filter(RegistrationAnswer.registration_id == registration_id).order_by(FormField.sort_order, FormField.id).all()


def registration_answers_for(db: Session, registration_ids: list[int]):
    if not registration_ids:
        return []
    return db.query(RegistrationAnswer, FormField).join(
        FormField, FormField.id == RegistrationAnswer.field_id
    ).filter(RegistrationAnswer.registration_id.in_(registration_ids)).order_by(
        RegistrationAnswer.registration_id, FormField.sort_order, FormField.id
    ).all()


def outbox_message(db: Session, outbox_id: int):
    return db.query(NotificationOutbox).filter(NotificationOutbox.id == outbox_id).with_for_update().first()
