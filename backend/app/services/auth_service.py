import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Organization, OrganizationSession
from app.repositories import organization_repository as repo
from app.repositories import session_repository
from app.schemas import AuthResponse, OrganizationOut, RegisterInput
from app.security import create_access_token, hash_password, read_access_claims, verify_password_or_dummy
from app.storage import delete_logo, save_logo


class AuthServiceError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def organization_out(organization: Organization) -> OrganizationOut:
    return OrganizationOut(id=organization.id, name=organization.name, email=organization.email,
                           phone=organization.phone, description=organization.description or "",
                           logo_url=organization.logo_path,
                           idle_timeout_minutes=settings.session_idle_timeout_minutes,
                           idle_warning_minutes=settings.session_idle_warning_minutes,
                           session_heartbeat_minutes=settings.session_heartbeat_minutes)


def _refresh_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _refresh_id(token: str) -> str | None:
    try:
        session_id, secret = token.split(".", maxsplit=1)
        UUID(session_id)
        return session_id if secret else None
    except (ValueError, AttributeError):
        return None


def _auth_response(organization: Organization, session: OrganizationSession, refresh_token: str):
    body = AuthResponse(
        access_token=create_access_token(organization.id, session.id),
        access_token_expires_in=settings.access_token_expire_minutes * 60,
        refresh_token_expires_in_days=settings.refresh_token_expire_days,
        organization=organization_out(organization),
    )
    return body, refresh_token


def _create_session(db: Session, organization: Organization):
    now = datetime.now(timezone.utc)
    session_id = str(uuid4())
    refresh_token = f"{session_id}.{secrets.token_urlsafe(48)}"
    session = OrganizationSession(
        id=session_id,
        organization_id=organization.id,
        refresh_token_hash=_refresh_hash(refresh_token),
        created_at=now,
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
        last_activity_at=now,
    )
    session_repository.create(db, session)
    return _auth_response(organization, session, refresh_token)


def register(db: Session, fields: RegisterInput, logo_upload, logo_contents: bytes | None):
    logo_path = save_logo(logo_upload, logo_contents) if logo_upload is not None and logo_contents is not None else None
    organization = Organization(name=fields.name, email=fields.email, phone=fields.phone,
                                password_hash=hash_password(fields.password), description=fields.description,
                                logo_path=logo_path)
    try:
        organization = repo.create(db, organization)
    except IntegrityError as exc:
        db.rollback()
        delete_logo(logo_path)
        raise AuthServiceError(409, "An organization with this email already exists") from exc
    return _create_session(db, organization)


def login(db: Session, email: str, password: str):
    organization = repo.by_email(db, email)
    password_hash = organization.password_hash if organization else None
    password_too_long = len(password.encode("utf-8")) > 72
    password_ok = (not password_too_long) and verify_password_or_dummy(password, password_hash)
    if not password_ok or organization is None or not organization.is_active:
        raise AuthServiceError(401, "Email or password is incorrect")
    return _create_session(db, organization)


def refresh(db: Session, refresh_token: str):
    session_id = _refresh_id(refresh_token)
    if session_id is None:
        raise AuthServiceError(401, "Refresh session is invalid. Sign in again.")
    session = session_repository.by_id(db, session_id, for_update=True)
    now = datetime.now(timezone.utc)
    if session is None or session.revoked_at is not None:
        raise AuthServiceError(401, "Refresh session is no longer active. Sign in again.")
    if session.expires_at <= now:
        session_repository.revoke(db, session, now)
        raise AuthServiceError(401, "Refresh session expired. Sign in again.")
    if session.last_activity_at <= now - timedelta(minutes=settings.session_idle_timeout_minutes):
        session_repository.revoke(db, session, now)
        raise AuthServiceError(401, "Your session expired after inactivity. Sign in again.")
    if not hmac.compare_digest(session.refresh_token_hash, _refresh_hash(refresh_token)):
        session_repository.revoke(db, session, now)
        raise AuthServiceError(401, "Refresh token is no longer valid. Sign in again.")
    organization = repo.by_id(db, session.organization_id)
    if organization is None or not organization.is_active:
        session_repository.revoke(db, session, now)
        raise AuthServiceError(401, "Organization account is inactive. Sign in again.")

    rotated_token = f"{session.id}.{secrets.token_urlsafe(48)}"
    session.refresh_token_hash = _refresh_hash(rotated_token)
    session.last_activity_at = now
    session_repository.save(db, session)
    return _auth_response(organization, session, rotated_token)


def organization_for_access_token(db: Session, token: str) -> Organization:
    claims = read_access_claims(token)
    if claims is None:
        raise AuthServiceError(401, "Sign in required")
    organization_id, session_id = claims
    session = session_repository.by_id(db, session_id)
    now = datetime.now(timezone.utc)
    if session is None or session.organization_id != organization_id or session.revoked_at is not None or session.expires_at <= now:
        raise AuthServiceError(401, "Session expired. Sign in again.")
    if session.last_activity_at <= now - timedelta(minutes=settings.session_idle_timeout_minutes):
        session_repository.revoke(db, session, now)
        raise AuthServiceError(401, "Your session expired after inactivity. Sign in again.")
    organization = repo.by_id(db, organization_id)
    if organization is None or not organization.is_active:
        raise AuthServiceError(401, "Sign in required")
    if session.last_activity_at <= now - timedelta(minutes=1):
        session_repository.touch(db, session, now)
    return organization


def revoke_refresh_session(db: Session, refresh_token: str | None) -> None:
    if not refresh_token:
        return
    session_id = _refresh_id(refresh_token)
    if session_id is None:
        return
    session = session_repository.by_id(db, session_id)
    if session is not None and hmac.compare_digest(session.refresh_token_hash, _refresh_hash(refresh_token)):
        session_repository.revoke(db, session, datetime.now(timezone.utc))
