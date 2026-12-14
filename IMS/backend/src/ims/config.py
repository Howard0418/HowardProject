"""IMS Safe Configuration Loader (Mock-First, Localhost-First, Read-Only)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings strictly respecting AGENTS.md safety defaults."""

    model_config = SettingsConfigDict(
        env_prefix="IMS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Literal["mock", "prod"] = Field(default="mock")
    app_name: str = Field(default="IMS — Investment Monitor System")
    formula_version: str = Field(default="v1.0")
    bind_host: str = Field(default="127.0.0.1")
    bind_port: int = Field(default=8000, ge=1, le=65535)
    data_dir: Path = Field(default=Path("data"))
    log_level: str = Field(default="INFO")
    display_timezone: str = Field(default="Asia/Taipei")
    quote_stale_threshold_seconds: int = Field(default=180, ge=5)
    sqlite_busy_timeout_ms: int = Field(default=5000, ge=500)
    real_broker_api_locked: bool = Field(default=True)
    subscription_budget_twd: int = Field(default=0, ge=0, le=0)

    @property
    def auto_trading_enabled(self) -> bool:
        """Hardcoded architectural guarantee: auto trading is permanently OFF."""
        return False

    @property
    def db_path(self) -> Path:
        """Strict physical database file separation between mock and prod."""
        filename = "ims_mock.db" if self.env == "mock" else "ims_prod.db"
        return self.data_dir / filename

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.db_path.as_posix()}"

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        level = value.strip().upper()
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if level not in allowed:
            raise ValueError(f"Unsupported log level: {value}")
        return level


def load_settings(**overrides: object) -> Settings:
    """Factory helper for Composition Root & isolated tests."""
    return Settings(**overrides)  # type: ignore[arg-type]
