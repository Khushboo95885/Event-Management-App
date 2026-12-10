from sqlalchemy.orm import Session

from app.models import Organization


def by_email(db: Session, email: str) -> Organization | None:
    return db.query(Organization).filter(Organization.email == email).first()


def by_id(db: Session, organization_id: int) -> Organization | None:
    return db.get(Organization, organization_id)


def create(db: Session, organization: Organization) -> Organization:
    db.add(organization)
    db.commit()
    db.refresh(organization)
    return organization
