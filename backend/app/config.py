from pathlib import Path
from urllib.parse import urlsplit

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Values loaded from the repository-root .env, with local defaults."""

    app_name: str = "Event Management API"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    secret_key: str = "dev-only-change-me"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/event_platform"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30
    session_idle_timeout_minutes: int = 30
    session_idle_warning_minutes: int = 2
    session_heartbeat_minutes: int = 10
    upload_dir: str = "backend/uploads"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = "noreply@eventhub.local"
    public_app_url: str = "http://localhost:5173"

    @field_validator("access_token_expire_minutes")
    @classmethod
    def cap_access_token_lifetime(cls, value: int) -> int:
        # An old deployment variable may still say 1440; never issue a day-long
        # bearer token after this session-management change.
        return min(max(value, 1), 15)

    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    @property
    def upload_path(self) -> Path:
        path = Path(self.upload_dir)
        return path if path.is_absolute() else PROJECT_ROOT / path

    @property
    def cors_origin_list(self) -> list[str]:
        # Render dashboard entries are often pasted with a trailing slash or
        # separated by newlines. Browsers send only scheme + host + port in the
        # Origin header, so normalize configured URLs to that exact shape.
        origins = self.cors_origins.replace(";", ",").replace("\n", ",").split(",")
        normalized = set()
        for value in origins:
            value = value.strip()
            if not value:
                continue
            parsed = urlsplit(value)
            if parsed.scheme in {"http", "https"} and parsed.netloc:
                normalized.add(f"{parsed.scheme.lower()}://{parsed.netloc.lower()}")
        return sorted(normalized)


settings = Settings()
