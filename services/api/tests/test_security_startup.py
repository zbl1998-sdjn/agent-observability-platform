import pytest

from agentops_api.core.config import get_settings
from agentops_api.main import create_app

pytestmark = pytest.mark.no_db


def test_production_startup_rejects_disabled_redaction(monkeypatch) -> None:
    monkeypatch.setenv("DEPLOYMENT_ENVIRONMENT", "production")
    monkeypatch.setenv("REDACTION_ENABLED", "false")
    monkeypatch.setenv("EVAL_EXECUTION_BACKEND", "durable_queue")
    get_settings.cache_clear()

    with pytest.raises(RuntimeError, match="REDACTION_ENABLED=false"):
        create_app()

    get_settings.cache_clear()


def test_production_startup_requires_durable_queue_eval_backend(monkeypatch) -> None:
    monkeypatch.setenv("DEPLOYMENT_ENVIRONMENT", "production")
    monkeypatch.setenv("REDACTION_ENABLED", "true")
    monkeypatch.setenv("EVAL_EXECUTION_BACKEND", "fastapi_background")
    get_settings.cache_clear()

    with pytest.raises(RuntimeError, match="durable_queue"):
        create_app()

    get_settings.cache_clear()


def test_production_startup_rejects_script_eval_targets(monkeypatch) -> None:
    monkeypatch.setenv("DEPLOYMENT_ENVIRONMENT", "production")
    monkeypatch.setenv("REDACTION_ENABLED", "true")
    monkeypatch.setenv("EVAL_EXECUTION_BACKEND", "durable_queue")
    monkeypatch.setenv("EVAL_SCRIPT_TARGETS_ENABLED", "true")
    get_settings.cache_clear()

    with pytest.raises(RuntimeError, match="script targets"):
        create_app()

    get_settings.cache_clear()


def test_production_startup_rejects_default_api_key_hash_pepper(monkeypatch) -> None:
    monkeypatch.setenv("DEPLOYMENT_ENVIRONMENT", "production")
    monkeypatch.setenv("REDACTION_ENABLED", "true")
    monkeypatch.setenv("EVAL_EXECUTION_BACKEND", "durable_queue")
    monkeypatch.setenv("EVAL_SCRIPT_TARGETS_ENABLED", "false")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://agentops_prod:rotated@db.internal:5432/agentops")
    monkeypatch.delenv("API_KEY_HASH_PEPPER", raising=False)
    get_settings.cache_clear()

    with pytest.raises(RuntimeError, match="API_KEY_HASH_PEPPER"):
        create_app()

    get_settings.cache_clear()


def test_production_startup_rejects_default_database_credentials(monkeypatch) -> None:
    monkeypatch.setenv("DEPLOYMENT_ENVIRONMENT", "production")
    monkeypatch.setenv("REDACTION_ENABLED", "true")
    monkeypatch.setenv("EVAL_EXECUTION_BACKEND", "durable_queue")
    monkeypatch.setenv("EVAL_SCRIPT_TARGETS_ENABLED", "false")
    monkeypatch.setenv("API_KEY_HASH_PEPPER", "rotated-production-pepper-with-enough-entropy")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://agentops:agentops@postgres:5432/agentops")
    get_settings.cache_clear()

    with pytest.raises(RuntimeError, match="default database credentials"):
        create_app()

    get_settings.cache_clear()
