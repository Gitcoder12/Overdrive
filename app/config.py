"""
Overdrive configuration.

Loads environment variables with validation.
Supports multiple LLM providers via LLM_PROVIDER.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("Overdrive.Config")


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Core App Settings ---
    app_name: str = "Overdrive"
    app_version: str = "1.1.0"
    debug: bool = False

    # --- Optional Production Auth & Rate Limiting ---
    api_key: str | None = Field(
        default=None,
        description="Optional API key enforced via constant-time comparison when non-empty",
    )
    rate_limit_rpm: int = Field(
        default=0,
        ge=0,
        le=60_000,
        description="Optional per-client requests-per-minute limit (0 disables rate limiting)",
    )
    rate_limit_max_clients: int = Field(default=2048, ge=16, le=100_000)

    # --- LLM Configuration ---
    llm_provider: str = Field(
        default="anthropic",
        description="anthropic | openai | google | groq | ollama | demo",
    )
    llm_model: str = Field(
        default="",
        description="Model name; empty = provider default",
    )
    max_tokens: int = Field(default=2000, ge=100, le=8000)
    provider_timeout_seconds: float = Field(default=30.0, ge=5.0, le=120.0)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)

    # --- Provider API Keys ---
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    google_api_key: str | None = None
    groq_api_key: str | None = None

    # --- Local / Self-Hosted ---
    ollama_base_url: str = "http://localhost:11434"

    # --- Telemetry Storage ---
    trace_db_path: str = Field(
        default="",
        description="Optional SQLite file path for persistent traces; empty uses in-memory ring buffer",
    )
    trace_max_rows: int = Field(default=10_000, ge=100, le=500_000)

    @field_validator("llm_provider")
    @classmethod
    def normalize_llm_provider(cls, value: str) -> str:
        """Normalize provider names so harmless whitespace/case differences do not break startup."""
        normalized = value.strip().lower()
        if not normalized:
            raise ValueError("LLM_PROVIDER must not be empty")
        return normalized

    @field_validator("ollama_base_url")
    @classmethod
    def validate_ollama_base_url(cls, value: str) -> str:
        """Accept only safe HTTP(S) base URLs without embedded credentials."""
        value = value.strip()
        try:
            parsed = urlsplit(value)
            _ = parsed.port
        except ValueError as exc:
            raise ValueError("OLLAMA_BASE_URL must be a valid HTTP(S) URL") from exc

        if (
            parsed.scheme.lower() not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError(
                "OLLAMA_BASE_URL must use HTTP(S), include a host, "
                "and omit credentials, query strings, and fragments"
            )
        return value

    @model_validator(mode="after")
    def validate_api_keys(self) -> Settings:
        """Warn when a configured remote provider is missing its API key."""
        provider = self.llm_provider.lower()

        key_map = {
            "anthropic": self.anthropic_api_key,
            "openai": self.openai_api_key,
            "google": self.google_api_key,
            "groq": self.groq_api_key,
        }

        if provider != "ollama" and provider in key_map and not key_map[provider]:
            logger.warning(
                "Missing API key for selected provider: %s. Provider requests will be unavailable.",
                provider.upper(),
            )

        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
