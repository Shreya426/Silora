from typing import Literal

from pydantic import Field, HttpUrl, SecretStr, TypeAdapter, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )
    app_name: str = Field(default="Silora API", pattern=r"\S")
    app_env: Literal["development", "test", "staging", "production"] = "development"
    api_v1_prefix: str = Field(default="/api/v1", pattern=r"^(/[a-zA-Z0-9_-]+)+$")
    frontend_origin: str = "http://localhost:3000"
    supabase_url: HttpUrl | None = None
    supabase_anon_key: SecretStr | None = None
    supabase_service_role_key: SecretStr | None = None
    groq_api_key: SecretStr | None = None
    groq_model: str | None = None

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
