import time
from datetime import datetime, timezone

from sqlalchemy import or_

from app.database import SessionLocal
from app.models import NotificationOutbox
from app.services.notification_service import send_registration_confirmation


def run(poll_seconds: int = 5, batch_size: int = 20) -> None:
    """Poll the transactional outbox and retry transient SMTP failures."""
    while True:
        db = SessionLocal()
        try:
            now = datetime.now(timezone.utc)
            ids = [row[0] for row in db.query(NotificationOutbox.id).filter(
                NotificationOutbox.attempt_count < 10,
                or_(
                    (NotificationOutbox.status.in_(("queued", "failed"))) & (NotificationOutbox.available_at <= now),
                    (NotificationOutbox.status == "sending") & (NotificationOutbox.locked_until <= now),
                ),
            ).order_by(NotificationOutbox.available_at, NotificationOutbox.id).limit(batch_size).all()]
        finally:
            db.close()
        for outbox_id in ids:
            send_registration_confirmation(outbox_id)
        if not ids:
            time.sleep(max(1, poll_seconds))


if __name__ == "__main__":
    run()
