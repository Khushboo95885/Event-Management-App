from fastapi import Cookie, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Organization
from app.services.auth_service import AuthServiceError, organization_for_access_token


def _bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, _, value = authorization.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        return None
    return value.strip()


def get_current_organization(
    authorization: str | None = Header(default=None),
    access_token: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
) -> Organization:
    """Load the organization from the JWT.

    The React app sends Authorization: Bearer <token>. The cookie is still
    accepted so an older session keeps working. Later routes that return
    events or registrations must use this and filter by organization.id.
    """
    token = _bearer_token(authorization) or access_token
    if not token:
        raise HTTPException(status_code=401, detail="Sign in required")

    try:
        return organization_for_access_token(db, token)
    except AuthServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
