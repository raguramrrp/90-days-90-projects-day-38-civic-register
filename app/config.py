"""Application configuration and environment settings."""

from __future__ import annotations

from datetime import datetime
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
IST = ZoneInfo("Asia/Kolkata")


class Settings(BaseSettings):
    """Typed application settings loaded from environment and .env file."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CIVIC REGISTER"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    debug: bool = False

    database_url: str = f"sqlite:///{(DATA_DIR / 'civic_register.db').as_posix()}"

    secret_key: str = "civic-register-dev-secret-change-in-production"
    session_expire_hours: int = 24

    admin_email: str = "editor@civicregister.local"
    admin_password: str = "ChangeMe123!"

    ingestion_enabled: bool = True
    ingestion_default_interval_minutes: int = 15
    ingestion_request_timeout_seconds: int = 15
    ingestion_user_agent: str = "CivicRegisterNewsBot/1.0 (+https://github.com/civic-register)"

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "alerts@civicregister.local"

    newsapi_key: str = ""
    gnews_api_key: str = ""


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()


def current_ist_now() -> datetime:
    """Return current timezone-aware datetime in IST."""
    return datetime.now(IST)


def current_edition_label(dt: datetime | None = None) -> str:
    """Compute newspaper edition label from local IST hour."""
    now = dt or current_ist_now()
    hour = now.hour
    if 5 <= hour < 12:
        return "Morning Edition"
    if 12 <= hour < 17:
        return "Afternoon Edition"
    return "Evening Edition"
