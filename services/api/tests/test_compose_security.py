from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.no_db


def test_compose_requires_explicit_database_secret_configuration() -> None:
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")

    assert "POSTGRES_PASSWORD: agentops" not in compose
    assert "postgresql+psycopg://agentops:agentops@postgres:5432/agentops" not in compose
    assert "${POSTGRES_PASSWORD:?" in compose
    assert "${COMPOSE_DATABASE_URL:?" in compose


def test_env_example_does_not_ship_a_database_password() -> None:
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")

    assert "POSTGRES_PASSWORD=agentops" not in env_example
    assert "postgresql+psycopg://agentops:agentops@" not in env_example
    assert "POSTGRES_PASSWORD=\n" in env_example
    assert "DATABASE_URL=\n" in env_example
    assert "COMPOSE_DATABASE_URL=\n" in env_example
