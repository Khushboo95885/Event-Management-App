from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile

from app.config import settings

UPLOAD_DIR = settings.upload_path / "logos"
EVENT_MEDIA_DIR = settings.upload_path / "events"
MAX_LOGO_BYTES = 2 * 1024 * 1024
MAX_EVENT_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
}


def _has_expected_signature(content_type: str, contents: bytes) -> bool:
    if content_type == "image/png":
        return contents.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/jpeg":
        return contents.startswith(b"\xff\xd8\xff")
    if content_type == "image/webp":
        return len(contents) >= 12 and contents[:4] == b"RIFF" and contents[8:12] == b"WEBP"
    return False


def save_logo(upload: UploadFile, contents: bytes) -> str:
    extension = ALLOWED_TYPES.get(upload.content_type or "")
    if extension is None:
        raise HTTPException(status_code=400, detail="Logo must be a PNG, JPG, or WebP image")
    if len(contents) == 0:
        raise HTTPException(status_code=400, detail="Logo file is empty")
    if len(contents) > MAX_LOGO_BYTES:
        raise HTTPException(status_code=400, detail="Logo must be 2 MB or smaller")
    if not _has_expected_signature(upload.content_type or "", contents):
        raise HTTPException(status_code=400, detail="Logo content does not match its image type")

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


def save_event_image(upload: UploadFile, contents: bytes) -> str:
    extension = ALLOWED_TYPES.get(upload.content_type or "")
    if extension is None:
        raise HTTPException(status_code=400, detail="Image must be a PNG, JPG, or WebP file")
    if not contents:
        raise HTTPException(status_code=400, detail="Image file is empty")
    if len(contents) > MAX_EVENT_IMAGE_BYTES:
        raise HTTPException(status_code=400, detail="Event images must be 5 MB or smaller")
    if not _has_expected_signature(upload.content_type or "", contents):
        raise HTTPException(status_code=400, detail="Image content does not match its image type")

    EVENT_MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}{extension}"
    (EVENT_MEDIA_DIR / filename).write_bytes(contents)
    return f"/uploads/events/{filename}"


def delete_event_image(image_url: str | None) -> None:
    if not image_url or not image_url.startswith("/uploads/events/"):
        return
    path = EVENT_MEDIA_DIR / Path(image_url).name
    if path.is_file():
        path.unlink()
