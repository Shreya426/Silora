from pathlib import Path
from typing import Literal

from pydantic import Field, HttpUrl, SecretStr, TypeAdapter, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8-sig",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )
    app_name: str = Field(default="Silora API", pattern=r"\S")
    app_env: Literal["development", "test", "staging", "production"] = "development"
    api_v1_prefix: str = Field(default="/api/v1", pattern=r"^(/[a-zA-Z0-9_-]+)+$")
    frontend_origin: str = "http://localhost:3000"
    supabase_url: HttpUrl | None = None
    supabase_publishable_key: SecretStr | None = None
    supabase_secret_key: SecretStr | None = Field(default=None, exclude=True, repr=False)
    supabase_jwks_url: HttpUrl | None = None

    governance_redaction_mode: Literal["label", "mask"] = "label"
    worker_database_url: SecretStr | None = Field(default=None, exclude=True, repr=False)
    worker_storage_socket: Path | None = None
    worker_poll_seconds: float = Field(default=2, ge=0.1, le=300)
    worker_lease_seconds: int = Field(default=90, ge=6, le=3600)
    worker_heartbeat_seconds: float = Field(default=20, ge=1, le=1200)
    worker_max_attempts: int = Field(default=3, ge=1, le=3)

    @model_validator(mode="after")
    def validate_heartbeat(self) -> "Settings":
        if self.worker_heartbeat_seconds * 2 >= self.worker_lease_seconds:
            raise ValueError("Heartbeat must be less than half the lease duration")
        return self

    converter_python: Path | None = None
    tesseract_executable: Path | None = None
    ocr_languages: str = Field(default="eng", pattern=r"^[a-z]{3,12}(\+[a-z]{3,12})*$")
    processing_temp_dir: Path | None = None
    processing_max_bytes: int = Field(default=25_000_000, ge=1, le=25_000_000)
    processing_max_pages: int = Field(default=50, ge=1, le=500)
    processing_max_pixels: int = Field(default=20_000_000, ge=1, le=40_000_000)
    processing_temp_bytes: int = Field(default=100_000_000, ge=1024, le=500_000_000)
    processing_timeout_seconds: int = Field(default=120, ge=1, le=1800)
    processing_formats: str = Field(
        default="pdf,png,jpg,jpeg,csv", pattern="^(pdf|png|jpg|jpeg|csv)(,(pdf|png|jpg|jpeg|csv))*$"
    )
    processing_concurrency: int = Field(default=1, ge=1, le=8)

    synthetic_review_guidance: bool = False
    groq_api_key: SecretStr | None = Field(default=None, exclude=True, repr=False)
    groq_extraction_model: str | None = Field(default=None, pattern=r"^[\w.-]+(?:/[\w.-]+)?$")
    groq_reasoning_model: str | None = Field(default=None, pattern=r"^[\w.-]+(?:/[\w.-]+)?$")

    @field_validator("frontend_origin")
    @classmethod
    def validate_origins(cls, value: str) -> str:
        origins = []
        for raw in value.split(","):
            url = TypeAdapter(HttpUrl).validate_python(raw.strip())
            if (
                url.path != "/"
                or url.query is not None
                or url.fragment is not None
                or url.username
                or url.password
                or "*" in str(url)
            ):
                raise ValueError("Expected an HTTP(S) origin")
            origins.append(str(url).rstrip("/"))
        return ",".join(origins)

    @model_validator(mode="after")
    def validate_supabase_configuration(self) -> "Settings":
        url = self.supabase_url
        key = self.supabase_publishable_key
        if bool(url) != bool(key) or (self.app_env in ("staging", "production") and not url):
            raise ValueError("Configure both Supabase URL and publishable key")
        if url and (
            url.username
            or url.password
            or url.query
            or url.fragment
            or url.path != "/"
            or (
                url.scheme != "https"
                and (
                    self.app_env not in ("development", "test")
                    or url.host not in ("localhost", "127.0.0.1")
                )
            )
        ):
            raise ValueError("Expected a secure Supabase origin")
        if key and not key.get_secret_value().startswith("sb_publishable_"):
            raise ValueError("Expected publishable key")
        if self.supabase_jwks_url and (
            not url or str(self.supabase_jwks_url) != f"{url}auth/v1/.well-known/jwks.json"
        ):
            raise ValueError("JWKS must use the configured Supabase project's signing keys")
        return self
