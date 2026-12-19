"""
Application settings.

Single source of truth for configuration. Every other module imports
`get_settings()` from here; nothing else reads environment variables directly.

Values come from (highest priority first):
  1. real environment variables (how AWS will supply them in production)
  2. the .env file at the repo root (local development)
  3. the defaults declared below
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Anchor the .env lookup to the repo root, not the current working directory.
# This file lives at <repo>/backend/app/core/config.py, so parents[3] is <repo>.
REPO_ROOT = Path(__file__).resolve().parents[3]
ENV_FILE = REPO_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        hide_input_in_errors=True,
        extra="ignore",  # .env also holds POSTGRES_* for docker compose
        case_sensitive=False,  # DATABASE_URL in .env maps to database_url here
    )

    # --- Required ----------------------------------------------------------
    database_url: str = Field(
        ...,  # no default: the app refuses to start without it
        repr=False,
        description="SQLAlchemy URL, e.g. postgresql://user:pass@localhost:5433/asanka",
    )

    # Provider settings. Missing secrets disable signed requests.
    metrics_token: SecretStr | None = None
    public_url: str = "https://localhost"
    staff_number: str = ""
    speech_mode: Literal["live", "mock"] = "mock"
    twilio_account_sid: str | None = None
    twilio_auth_token: SecretStr | None = None
    khaya_api_key: SecretStr | None = None
    clover_mode: Literal["sandbox", "mock"] = "mock"
    clover_order_type: str = ""
    clover_api_key: SecretStr | None = None
    clover_merchant_id: str | None = None

    # --- Runtime -----------------------------------------------------------
    environment: str = "development"  # "development" | "production"
    log_level: str = "INFO"

    @field_validator("database_url")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        """
        Pin the driver in the URL.

        SQLAlchemy 2.1 made a bare 'postgresql://' default to the psycopg 3
        driver. This project uses psycopg2 (a locked decision), so rewrite the
        scheme to 'postgresql+psycopg2://' whatever form .env supplies.
        'postgres://' (the old short form some hosts hand out) is accepted too.
        """
        for prefix in ("postgresql+psycopg2://", "postgresql://", "postgres://"):
            if value.startswith(prefix):
                return "postgresql+psycopg2://" + value[len(prefix) :]
        raise ValueError("DATABASE_URL must be a postgresql:// URL")

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    """
    Build the settings object once and reuse it.

    Reading and validating .env on every call would be wasteful, and a cached
    function (instead of a module-level instance) lets tests swap in different
    settings by clearing the cache.
    """
    return Settings()
