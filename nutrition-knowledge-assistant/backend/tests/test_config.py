from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings

PROJECT_ROOT = Path(__file__).parents[2]
COMPOSE = PROJECT_ROOT / "docker-compose.yml"
ENV_EXAMPLE = PROJECT_ROOT / ".env.example"


def test_missing_database_url_fails_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings()


def test_compose_declares_pgvector_healthcheck_and_persistent_volume() -> None:
    text = COMPOSE.read_text(encoding="utf-8")
    assert "pgvector" in text
    assert "healthcheck:" in text
    assert "pgdata:" in text
    assert 'command: ["alembic", "upgrade", "head"]' in text


def test_env_example_contains_placeholders_without_real_credentials() -> None:
    text = ENV_EXAMPLE.read_text(encoding="utf-8")
    assert "DATABASE_URL=" in text
    assert "OPENAI_API_KEY=replace-me" in text
    assert "LANGFUSE_PUBLIC_KEY=replace-me" in text
    assert "sk-" not in text
