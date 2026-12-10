from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import settings

# Used when the email is unknown so login takes a similar amount of time either way.
_DUMMY_HASH = bcrypt.hashpw(b"not-a-real-password", bcrypt.gensalt())


def hash_password(password: str) -> str:
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def verify_password_or_dummy(password: str, password_hash: str | None) -> bool:
    if password_hash is None:
        bcrypt.checkpw(password.encode("utf-8"), _DUMMY_HASH)
        return False
    return verify_password(password, password_hash)


def create_access_token(organization_id: int, session_id: str) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": str(organization_id), "sid": session_id, "exp": expires_at}
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def read_access_claims(token: str) -> tuple[int, str] | None:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        organization_id = int(payload["sub"])
        session_id = str(payload["sid"])
        if not session_id:
            return None
        return organization_id, session_id
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        return None
