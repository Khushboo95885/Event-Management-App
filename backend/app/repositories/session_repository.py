from datetime import datetime

from sqlalchemy.orm import Session

from app.models import OrganizationSession


def by_id(db: Session, session_id: str, *, for_update: bool = False) -> OrganizationSession | None:
    query = db.query(OrganizationSession).filter(OrganizationSession.id == session_id)
    if for_update:
        query = query.with_for_update()
    return query.first()


def create(db: Session, session: OrganizationSession) -> OrganizationSession:
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def save(db: Session, session: OrganizationSession) -> OrganizationSession:
    db.commit()
    db.refresh(session)
    return session


def revoke(db: Session, session: OrganizationSession, now: datetime) -> None:
    if session.revoked_at is None:
        session.revoked_at = now
        db.commit()


def touch(db: Session, session: OrganizationSession, now: datetime) -> None:
    session.last_activity_at = now
    db.commit()


def by_refresh_session(db: Session, session_id: str) -> OrganizationSession | None:
    return by_id(db, session_id)
