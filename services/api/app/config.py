"""API configuration from environment variables (see .env.example)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_HERE = Path(__file__).resolve()
# Repo layout: <repo>/services/api/app/config.py -> <repo>/tasks. In Docker TASKS_DIR is set explicitly.
REPO_TASKS_DIR = _HERE.parents[3] / "tasks" if len(_HERE.parents) > 3 else Path("/app/tasks")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    database_url: str = "sqlite:///./sandbox-dev.db"
    cors_origins: str = "http://localhost:3000"
    cors_origin_regex: str | None = None

    tasks_dir: Path = REPO_TASKS_DIR
    runner_url: str = "http://localhost:8080"
    runner_shared_secret: str = ""
    runner_http_timeout_seconds: float = 120.0

    admin_token: str | None = None

    max_request_bytes: int = 2 * 1_048_576
    max_workspace_bytes: int = 1_048_576
    max_file_bytes: int = 262_144
    max_files: int = 200
    max_folders: int = 100
    max_stored_output_chars: int = 65_536
    runs_per_minute: int = 20

    @field_validator("database_url")
    @classmethod
    def _normalize_db_url(cls, v: str) -> str:
        # Render and most hosts hand out postgres:// or postgresql:// URLs; SQLAlchemy needs the driver.
        if v.startswith("postgres://"):
            v = "postgresql://" + v[len("postgres://"):]
        if v.startswith("postgresql://"):
            v = "postgresql+psycopg://" + v[len("postgresql://"):]
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
