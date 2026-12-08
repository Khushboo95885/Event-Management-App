from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.deps import get_current_organization
from app.models import Organization
from app.schemas import AuthResponse, LoginRequest, OrganizationOut, RegisterInput
from app.security import create_access_token, hash_password, verify_password_or_dummy
from app.storage import delete_logo, save_logo

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _readable_error(exc: ValidationError) -> str:
    message = exc.errors()[0]["msg"]
    prefix = "Value error, "
    if message.startswith(prefix):
        return message[len(prefix) :]
    return message


def _to_out(organization: Organization) -> OrganizationOut:
    return OrganizationOut(
        id=organization.id,
        name=organization.name,
        email=organization.email,
        phone=organization.phone,
        description=organization.description or "",
        logo_url=organization.logo_path,
    )


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )


def _auth_response(response: Response, organization: Organization) -> AuthResponse:
    token = create_access_token(organization.id)
    _set_auth_cookie(response, token)
    return AuthResponse(access_token=token, organization=_to_out(organization))


@router.post("/register", response_model=AuthResponse)
async def register(
    response: Response,
    name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(...),
    password: str = Form(...),
    description: str = Form(""),
    logo: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    try:
        fields = RegisterInput(
            name=name,
            email=email,
            phone=phone,
            password=password,
            description=description,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=_readable_error(exc)) from exc

    logo_url = None
    if logo is not None and logo.filename:
        logo_url = save_logo(logo, await logo.read())

    organization = Organization(
        name=fields.name,
        email=fields.email,
        phone=fields.phone,
        password_hash=hash_password(fields.password),
        description=fields.description,
        logo_path=logo_url,
    )
    db.add(organization)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        delete_logo(logo_url)
        raise HTTPException(status_code=409, detail="An organization with this email already exists")
    db.refresh(organization)

    return _auth_response(response, organization)


@router.post("/login", response_model=AuthResponse)
def login(body: LoginRequest, response: Response, db: Session = Depends(get_db)):
    organization = db.query(Organization).filter(Organization.email == body.email).first()
    password_hash = organization.password_hash if organization else None
    password_too_long = len(body.password.encode("utf-8")) > 72
    password_ok = (not password_too_long) and verify_password_or_dummy(body.password, password_hash)
    if not password_ok or organization is None:
        raise HTTPException(status_code=401, detail="Email or password is incorrect")

    return _auth_response(response, organization)


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("access_token", path="/")
    return {"status": "ok"}


@router.get("/me", response_model=OrganizationOut)
def me(organization: Organization = Depends(get_current_organization)):
    return _to_out(organization)
