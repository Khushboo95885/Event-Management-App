from fastapi import APIRouter, Cookie, Depends, File, Form, HTTPException, Request, Response, UploadFile
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.deps import get_current_organization
from app.models import Organization
from app.schemas import AuthResponse, LoginRequest, OrganizationOut, RegisterInput
from app.services import auth_service
from app.services.auth_service import AuthServiceError
from app.storage import MAX_LOGO_BYTES

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _readable_error(exc: ValidationError) -> str:
    message = exc.errors()[0]["msg"]
    prefix = "Value error, "
    return message[len(prefix):] if message.startswith(prefix) else message


def _raise_service_error(exc: AuthServiceError):
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


def _set_auth_cookies(response: Response, token: str, refresh_token: str, request: Request) -> None:
    origin = request.headers.get("origin", "")
    secure = request.url.scheme == "https" or origin.lower().startswith("https://")
    same_site = "none" if secure else "lax"
    response.set_cookie(key="access_token", value=token, httponly=True, samesite=same_site,
                        secure=secure, max_age=settings.access_token_expire_minutes * 60, path="/")
    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, samesite=same_site,
                        secure=secure, max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
                        path="/api/auth")


def _respond(response: Response, result, request: Request) -> AuthResponse:
    body, refresh_token = result
    _set_auth_cookies(response, body.access_token, refresh_token, request)
    return body


@router.post("/register", response_model=AuthResponse)
async def register(
    response: Response,
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(...),
    password: str = Form(...),
    description: str = Form(""),
    logo: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    try:
        fields = RegisterInput(name=name, email=email, phone=phone, password=password, description=description)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=_readable_error(exc)) from exc
    try:
        result = auth_service.register(db, fields, logo, await logo.read(MAX_LOGO_BYTES + 1) if logo and logo.filename else None)
    except AuthServiceError as exc:
        _raise_service_error(exc)
    return _respond(response, result, request)


@router.post("/login", response_model=AuthResponse)
def login(body: LoginRequest, response: Response, request: Request, db: Session = Depends(get_db)):
    try:
        result = auth_service.login(db, body.email, body.password)
    except AuthServiceError as exc:
        _raise_service_error(exc)
    return _respond(response, result, request)


@router.post("/refresh", response_model=AuthResponse)
def refresh(
    response: Response,
    request: Request,
    refresh_token: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    if not refresh_token:
        raise HTTPException(status_code=401, detail="Refresh session is missing. Sign in again.")
    try:
        result = auth_service.refresh(db, refresh_token)
    except AuthServiceError as exc:
        _raise_service_error(exc)
    return _respond(response, result, request)


@router.post("/logout")
def logout(response: Response, refresh_token: str | None = Cookie(default=None), db: Session = Depends(get_db)):
    auth_service.revoke_refresh_session(db, refresh_token)
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/api/auth")
    return {"status": "ok"}


@router.get("/me", response_model=OrganizationOut)
def me(organization: Organization = Depends(get_current_organization)):
    return auth_service.organization_out(organization)
