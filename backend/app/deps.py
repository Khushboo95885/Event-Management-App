from fastapi import Cookie, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Organization
from app.security import read_organization_id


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

    organization_id = read_organization_id(token)
    if organization_id is None:
        raise HTTPException(status_code=401, detail="Sign in required")

    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(status_code=401, detail="Sign in required")
    return organization
