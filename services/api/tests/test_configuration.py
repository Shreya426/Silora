from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import REPOSITORY_ROOT, Settings


def test_settings_from_shared_file(tmp_path: Path) -> None:
    assert REPOSITORY_ROOT == Path(__file__).resolve().parents[3]
    fixture = tmp_path / "synthetic-settings"
    fixture.write_text(
        "SUPABASE_URL=https://project.example\n"
        "SUPABASE_PUBLISHABLE_KEY=sb_publishable_fixture\n"
        "SUPABASE_JWKS_URL=https://project.example/auth/v1/.well-known/jwks.json\n"
        "NEXT_PUBLIC_API_URL=http://localhost:8000\n"
        "SUPABASE_SECRET_KEY=unused\n"
        "GROQ_API_KEY=synthetic\n"
        "GROQ_EXTRACTION_MODEL=openai/gpt-oss-20b\n"
        "GROQ_REASONING_MODEL=openai/gpt-oss-120b\n",
        encoding="utf-8",
    )
    settings = Settings(_env_file=fixture)
    assert settings.groq_extraction_model == "openai/gpt-oss-20b"
    assert settings.groq_reasoning_model == "openai/gpt-oss-120b"
    assert "groq_api_key" not in settings.model_dump()
    assert settings.supabase_jwks_url is not None
    assert settings.supabase_jwks_url.host == "project.example"
    assert "supabase_secret_key" not in settings.model_dump()


@pytest.mark.parametrize("field", ["groq_extraction_model", "groq_reasoning_model"])
def test_invalid_model_identifier_rejected(field: str) -> None:
    with pytest.raises(ValidationError):
        Settings.model_validate({field: "openai/gpt-oss-20b\\"})


def test_foreign_signing_keys_rejected() -> None:
    with pytest.raises(ValidationError, match="JWKS"):
        Settings.model_validate(
            {
                "supabase_url": "https://project.example",
                "supabase_publishable_key": "sb_publishable_fixture",
                "supabase_jwks_url": "https://foreign.example/auth/v1/.well-known/jwks.json",
            }
        )
