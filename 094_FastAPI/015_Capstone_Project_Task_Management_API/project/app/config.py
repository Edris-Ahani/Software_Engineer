"""Typed 12-Factor configuration loaded from environment variables."""

from __future__ import annotations

import os
from typing import Mapping

from pydantic import BaseModel, Field


class AppSettings(BaseModel):
    """Application settings validated strictly at startup."""

    app_name: str = Field(default="Task Management API", min_length=1)
    environment: str = Field(
        default="development",
        pattern=r"^(development|staging|production|test)$",
    )
    database_url: str = Field(default="sqlite:///./capstone_tasks.db", min_length=1)
    jwt_secret_key: str = Field(
        default="dev-only-change-me-in-production-32-bytes-minimum-key!",
        min_length=32,
    )
    jwt_algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=60, ge=1, le=1440)
    default_page_size: int = Field(default=20, ge=1, le=100)
    max_page_size: int = Field(default=100, ge=1, le=500)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "AppSettings":
        """Construct settings from environment variables."""
        source = os.environ if env is None else env
        return cls(
            app_name=source.get("TASK_API_NAME", "Task Management API"),
            environment=source.get("TASK_API_ENV", "development"),
            database_url=source.get("TASK_API_DATABASE_URL", "sqlite:///./capstone_tasks.db"),
            jwt_secret_key=source.get(
                "TASK_API_JWT_SECRET_KEY",
                "dev-only-change-me-in-production-32-bytes-minimum-key!",
            ),
            jwt_algorithm=source.get("TASK_API_JWT_ALGORITHM", "HS256"),
            access_token_expire_minutes=int(
                source.get("TASK_API_TOKEN_EXPIRE_MINUTES", "60")
            ),
            default_page_size=int(source.get("TASK_API_DEFAULT_PAGE_SIZE", "20")),
            max_page_size=int(source.get("TASK_API_MAX_PAGE_SIZE", "100")),
        )
