from __future__ import annotations

import json
import re
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Ai-Researcher-Open/backend/app/core/config.py -> project root (public repo)
PROJECT_ROOT = Path(__file__).resolve().parents[3]
REPO_ROOT = PROJECT_ROOT.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "AI Researcher"
    environment: Literal["development", "test", "production"] = "development"
    host: str = "127.0.0.1"
    port: int = 8787
    local_mode: bool = False

    data_dir: Path = PROJECT_ROOT / "data"

    jwt_secret: str = "dev-only-change-me-to-a-long-random-string"
    app_encryption_key: str = "0" * 64

    admin_email: str = "admin@example.com"
    admin_password: str = "ChangeMe123!"
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:1420,http://127.0.0.1:1420,"
        "http://tauri.localhost,https://tauri.localhost,tauri://localhost"
    )

    contact_email: str | None = None
    semantic_scholar_api_key: str | None = None

    platform_openai_api_key: str | None = None
    platform_openai_base_url: str = "https://api.openai.com/v1"
    platform_openai_model: str = "gpt-4o-mini"

    embeddings_mode: Literal["auto", "hash", "off"] = "auto"
    embedding_model: str = "text-embedding-3-small"
    ollama_embedding_model: str = "nomic-embed-text"

    platform_key_allow_free: bool = False
    max_upload_mb: int = 25

    @field_validator("data_dir", mode="before")
    @classmethod
    def resolve_data_dir(cls, value: str | Path) -> Path:
        path = Path(value).expanduser()
        return path.resolve() if path.is_absolute() else (PROJECT_ROOT / path).resolve()

    @field_validator("admin_email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.local_mode:
            self._ensure_local_secrets()
        elif self.environment == "production":
            if self.jwt_secret.startswith("dev-only") or len(self.jwt_secret) < 32:
                raise ValueError("JWT_SECRET must be a strong random value in production")
            if set(self.app_encryption_key) == {"0"}:
                raise ValueError("APP_ENCRYPTION_KEY must be set in production")
            if self.admin_password == "ChangeMe123!":
                raise ValueError("ADMIN_PASSWORD must be changed in production")
        if len(self.app_encryption_key) != 64:
            raise ValueError("APP_ENCRYPTION_KEY must be 64 hex characters")
        try:
            bytes.fromhex(self.app_encryption_key)
        except ValueError as exc:
            raise ValueError("APP_ENCRYPTION_KEY must be valid hex") from exc
        return self

    @property
    def database_path(self) -> Path:
        return self.data_dir / "ai-researcher.db"

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.database_path.as_posix()}"

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    def _ensure_local_secrets(self) -> None:
        """Keep desktop secrets stable across restarts.

        A desktop install must not fall back to the public development defaults.
        Values supplied by the environment still win; otherwise one strong JWT
        secret and AES key are generated on first launch and reused afterwards.
        The file lives inside the local data directory, which is gitignored.
        """
        path = self.data_dir / "secrets.json"
        stored: dict[str, str] = {}
        if path.exists():
            try:
                parsed = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(parsed, dict):
                    stored = {
                        key: value
                        for key, value in parsed.items()
                        if isinstance(key, str) and isinstance(value, str)
                    }
            except (OSError, ValueError):
                stored = {}

        changed = False
        jwt_secret = stored.get("jwtSecret")
        if not jwt_secret or len(jwt_secret) < 32:
            jwt_secret = secrets.token_urlsafe(48)
            stored["jwtSecret"] = jwt_secret
            changed = True

        encryption_key = stored.get("appEncryptionKey")
        if not encryption_key or not re.fullmatch(r"[0-9a-fA-F]{64}", encryption_key):
            encryption_key = secrets.token_hex(32)
            stored["appEncryptionKey"] = encryption_key
            changed = True

        if self.jwt_secret.startswith("dev-only") or len(self.jwt_secret) < 32:
            self.jwt_secret = jwt_secret
        if set(self.app_encryption_key) == {"0"}:
            self.app_encryption_key = encryption_key

        if changed:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(stored, indent=2), encoding="utf-8")


    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
