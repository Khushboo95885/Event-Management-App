from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Values loaded from backend/.env, with safe local defaults."""

    app_name: str = "Event Management API"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    secret_key: str = "dev-only-change-me"
    database_url: str = "sqlite:///./event.db"
    access_token_expire_minutes: int = 1440

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
