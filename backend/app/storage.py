from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile

from app.config import settings

UPLOAD_DIR = settings.upload_path / "logos"
MAX_LOGO_BYTES = 2 * 1024 * 1024
ALLOWED_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
}


def save_logo(upload: UploadFile, contents: bytes) -> str:
    extension = ALLOWED_TYPES.get(upload.content_type or "")
    if extension is None:
        raise HTTPException(status_code=400, detail="Logo must be a PNG, JPG, or WebP image")
    if len(contents) == 0:
        raise HTTPException(status_code=400, detail="Logo file is empty")
    if len(contents) > MAX_LOGO_BYTES:
        raise HTTPException(status_code=400, detail="Logo must be 2 MB or smaller")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}{extension}"
    (UPLOAD_DIR / filename).write_bytes(contents)
    return f"/uploads/logos/{filename}"


def delete_logo(logo_url: str | None) -> None:
    if not logo_url or not logo_url.startswith("/uploads/logos/"):
        return
    filename = Path(logo_url).name
    path = UPLOAD_DIR / filename
    if path.is_file():
        path.unlink()
