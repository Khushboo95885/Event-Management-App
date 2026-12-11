import smtplib
import hashlib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from app.config import settings
from app.database import SessionLocal
from app.repositories.registration_repository import outbox_message


def send_registration_confirmation(outbox_id: int) -> None:
    """Deliver one committed outbox item; mail failures never roll back a registration."""
    db = SessionLocal()
    try:
        message_row = outbox_message(db, outbox_id)
        now = datetime.now(timezone.utc)
        if message_row is None or message_row.status == "sent":
            return
        if message_row.status == "sending" and message_row.locked_until and message_row.locked_until > now:
            return
        if not settings.smtp_host:
            message_row.status = "failed"
            message_row.attempt_count += 1
            message_row.last_error = "SMTP is not configured"
            message_row.available_at = now + timedelta(minutes=min(60, 2 ** min(message_row.attempt_count, 5)))
            db.commit()
            return
        message_row.status = "sending"
        message_row.locked_until = now + timedelta(minutes=5)
        message_row.attempt_count += 1
        db.commit()
        payload = message_row.payload or {}
        email = EmailMessage()
        event_name = " ".join(str(payload.get("event_name", "Event")).splitlines())[:200]
        email["Subject"] = f"Registration confirmed: {event_name}"
        email["From"] = settings.smtp_from_email
        email["To"] = message_row.recipient_email
        stable_id = hashlib.sha256(message_row.idempotency_key.encode()).hexdigest()[:32]
        email["Message-ID"] = f"<eventflow-{stable_id}@eventflow.local>"
        email.set_content(
            "Your registration is confirmed.\n\n"
            f"Event: {payload.get('event_name', 'Event')}\n"
            f"Date: {payload.get('event_date', '')}\n"
            f"Ticket: {payload.get('ticket_category', '')}\n"
            f"Registration ID: {payload.get('registration_code', '')}\n"
        )
        if settings.smtp_port == 465:
            client = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=15)
        else:
            client = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15)
        with client as smtp:
            if settings.smtp_port != 465:
                smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(email)
        message_row.status = "sent"
        message_row.sent_at = datetime.now(timezone.utc)
        message_row.locked_until = None
        message_row.last_error = None
        db.commit()
    except Exception as exc:
        db.rollback()
        row = outbox_message(db, outbox_id)
        if row is not None:
            row.status = "failed"
            row.locked_until = None
            row.available_at = datetime.now(timezone.utc) + timedelta(minutes=min(60, 2 ** min(row.attempt_count, 5)))
            row.last_error = type(exc).__name__
            db.commit()
    finally:
        db.close()
