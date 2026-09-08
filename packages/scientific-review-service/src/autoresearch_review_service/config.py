from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ReviewServiceSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env.local", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    projects_dir: Path = Field(
        default=Path("paper-projects"),
        alias="AUTORESEARCH_REVIEW_PROJECTS_DIR",
    )
    db_path: Path = Field(
        default=Path("var/scientific-review.sqlite3"),
        alias="AUTORESEARCH_REVIEW_DB_PATH",
    )
    host: str = Field(default="127.0.0.1", alias="AUTORESEARCH_REVIEW_HOST")
    port: int = Field(default=8020, ge=1, le=65535, alias="AUTORESEARCH_REVIEW_PORT")

    def ensure_runtime_dirs(self) -> None:
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def safe_summary(self) -> dict[str, object]:
        return {
            "projects_dir": str(self.projects_dir),
            "db_path": str(self.db_path),
            "host": self.host,
            "port": self.port,
        }
