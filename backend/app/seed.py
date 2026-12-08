from sqlalchemy.orm import Session

from app.models import Organization
from app.security import hash_password

DEMO_EMAIL = "demo@eventhub.local"
DEMO_PASSWORD = "DemoPass123"


def seed_demo_organization(db: Session) -> None:
    existing = db.query(Organization).filter(Organization.email == DEMO_EMAIL).first()
    if existing is not None:
        return

    db.add(
        Organization(
            name="Demo Organization",
            email=DEMO_EMAIL,
            phone="+919876543210",
            password_hash=hash_password(DEMO_PASSWORD),
            description="Sample organization for local testing.",
        )
    )
    db.commit()
