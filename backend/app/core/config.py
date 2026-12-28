from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from cryptography.fernet import Fernet
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "ISTARON INTELLIGENCE"
    APP_TAGLINE: str = "One Search. Multiple Intelligence Sources. One Consolidated Report."
    APP_DIVISION: str = "MULTI-SOURCE DIGITAL INTELLIGENCE & INVESTIGATION PLATFORM"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"

    SECRET_KEY: str = "istaron-dev-secret-key-change-in-production-64-chars-minimum"
    API_KEY_ENCRYPTION_KEY: str = ""

    # Defaults to local SQLite for zero-friction local dev/test; set PostgreSQL URL in production
    DATABASE_URL: str = "sqlite:///./istaron_dev.db"
    REDIS_URL: str = "redis://localhost:6379/0"

    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_URL: str = "http://localhost:8000"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    RETENTION_DAYS: int = 90
    RATE_LIMIT_REQUESTS: int = 120
    RATE_LIMIT_WINDOW_SECONDS: int = 60
    HTTPS_ONLY: bool = False
    REPORT_STORAGE_DIR: str = "storage/reports"

    # Optional provider credentials from env
    NUMVERIFY_API_KEY: str = ""
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    HIBP_API_KEY: str = ""
    IPINFO_TOKEN: str = ""
    ABUSEIPDB_API_KEY: str = ""
    IMEI_API_KEY: str = ""
    VEHICLE_API_KEY: str = ""

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def report_dir_path(self) -> Path:
        p = Path(self.REPORT_STORAGE_DIR)
        p.mkdir(parents=True, exist_ok=True)
        return p

    def get_fernet_key(self) -> bytes:
        if self.API_KEY_ENCRYPTION_KEY:
            return self.API_KEY_ENCRYPTION_KEY.encode("utf-8")
        # Deterministic dev key derived from SECRET_KEY only when API_KEY_ENCRYPTION_KEY is unset
        import base64
        import hashlib

        digest = hashlib.sha256(self.SECRET_KEY.encode("utf-8")).digest()
        return base64.urlsafe_b64encode(digest)


@lru_cache
def get_settings() -> Settings:
    return Settings()
