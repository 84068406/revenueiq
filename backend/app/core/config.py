from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "RevenueIQ"
    APP_ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    # Database: PostgreSQL in production/Docker; SQLite locally when Postgres is absent
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'revenueiq.db').as_posix()}"

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        # Supabase/Neon hand out postgresql:// (or postgres://) URLs, which
        # SQLAlchemy maps to psycopg2 — not installed. We ship psycopg (v3).
        if value.startswith("postgres://"):
            return "postgresql+psycopg://" + value[len("postgres://") :]
        if value.startswith("postgresql://"):
            return "postgresql+psycopg://" + value[len("postgresql://") :]
        return value

    # Security
    SECRET_KEY: str = os.getenv(
        "REVENUEIQ_SECRET_KEY",
        "revenueiq-dev-only-change-in-production-9c4f2a8b1d6e7f0a3c5b2d9e8f1a",
    )
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 12
    ALGORITHM: str = "HS256"
    COOKIE_NAME: str = "revenueiq_access_token"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Uploads & Reports
    MAX_UPLOAD_MB: int = 25
    UPLOAD_DIR: str = str(BASE_DIR / "storage" / "uploads")
    MODEL_DIR: str = str(BASE_DIR / "storage" / "models")
    REPORT_DIR: str = str(BASE_DIR / "storage" / "reports")

    # Rate limiting (requests per window)
    AUTH_RATE_LIMIT: int = 40
    AUTH_RATE_WINDOW_SECONDS: int = 60

    # Optional Redis URL (for production background jobs/caching)
    REDIS_URL: str = ""

    # Email delivery (SMTP or Resend). When unconfigured, emails are recorded honestly in dev outbox.
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:3000")
    EMAIL_PROVIDER: str = os.getenv("EMAIL_PROVIDER", "")  # "smtp", "resend", or ""
    EMAIL_FROM: str = os.getenv("EMAIL_FROM", "RevenueIQ <noreply@revenueiq.app>")
    SMTP_HOST: str = os.getenv("SMTP_HOST", "")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: str = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    SMTP_USE_TLS: bool = os.getenv("SMTP_USE_TLS", "true").lower() in ("true", "1", "yes")
    RESEND_API_KEY: str = os.getenv("RESEND_API_KEY", "")
    RESET_TOKEN_EXPIRE_MINUTES: int = 20
    VERIFY_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    # Demo workspace
    DEMO_SEED_ON_STARTUP: bool = True
    DEMO_ADMIN_EMAIL: str = "demo@revenueiq.app"
    DEMO_ADMIN_PASSWORD: str = "RevenueIQ#Demo2026"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    for path in (settings.UPLOAD_DIR, settings.MODEL_DIR, settings.REPORT_DIR):
        Path(path).mkdir(parents=True, exist_ok=True)
    return settings
