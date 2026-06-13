from collections.abc import Generator

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from agentops_api.core.config import get_settings
from agentops_api.core.security import hash_api_key
from agentops_api.db.models import (
    ApiKey,
    AuditLog,
    EvalCase,
    EvalDataset,
    EvalJob,
    EvalResult,
    EvalRun,
    IdempotencyRecord,
    McpMessage,
    Project,
    Span,
    Team,
    ToolCall,
    Trace,
)
from agentops_api.db.session import SessionLocal

DEV_TEAM_ID = "00000000-0000-4000-8000-000000000001"
DEV_PROJECT_ID = "00000000-0000-4000-8000-000000000002"
DEV_API_KEY_ID = "00000000-0000-4000-8000-000000000003"
DEV_API_KEY = "dev_project_key"
AUTH_HEADERS = {"X-API-Key": DEV_API_KEY}


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "no_db: static tests that do not need the database cleanup fixture",
    )


@pytest.fixture(autouse=True)
def reset_settings_cache() -> Generator[None, None, None]:
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def clean_dev_project(request: pytest.FixtureRequest) -> Generator[None, None, None]:
    if request.node.get_closest_marker("no_db"):
        yield
        return

    with SessionLocal() as session:
        _ensure_dev_project(session)
        _delete_dev_audit_logs(session)
        _delete_dev_idempotency_records(session)
        _delete_extra_api_keys(session)
        _delete_dev_traces(session)
        session.commit()
    yield
    with SessionLocal() as session:
        _delete_dev_traces(session)
        _delete_dev_audit_logs(session)
        _delete_dev_idempotency_records(session)
        _delete_extra_api_keys(session)
        session.commit()


def _ensure_dev_project(session: Session) -> None:
    team = session.get(Team, DEV_TEAM_ID)
    if team is None:
        session.add(Team(id=DEV_TEAM_ID, name="Development Team"))
    project = session.get(Project, DEV_PROJECT_ID)
    if project is None:
        session.add(
            Project(
                id=DEV_PROJECT_ID,
                team_id=DEV_TEAM_ID,
                name="Development Project",
                slug="dev",
            )
        )
    api_key = session.get(ApiKey, DEV_API_KEY_ID)
    if api_key is None:
        session.add(
            ApiKey(
                id=DEV_API_KEY_ID,
                project_id=DEV_PROJECT_ID,
                name="Development key",
                key_hash=hash_api_key(DEV_API_KEY),
                key_prefix="dev_project",
                scopes={
                    "traces:read": True,
                    "traces:write": True,
                    "evals:read": True,
                    "evals:write": True,
                    "api_keys:read": True,
                    "api_keys:write": True,
                },
            )
        )
    else:
        api_key.key_hash = hash_api_key(DEV_API_KEY)
        api_key.key_prefix = "dev_project"
        api_key.scopes = {
            **(api_key.scopes or {}),
            "traces:read": True,
            "traces:write": True,
            "evals:read": True,
            "evals:write": True,
            "api_keys:read": True,
            "api_keys:write": True,
        }


def _delete_dev_traces(session: Session) -> None:
    trace_ids = list(
        session.scalars(select(Trace.id).where(Trace.project_id == DEV_PROJECT_ID)).all()
    )
    if not trace_ids:
        _delete_dev_evals(session)
        return
    span_ids = list(session.scalars(select(Span.id).where(Span.trace_id.in_(trace_ids))).all())
    if span_ids:
        session.execute(delete(McpMessage).where(McpMessage.span_id.in_(span_ids)))
        session.execute(delete(ToolCall).where(ToolCall.span_id.in_(span_ids)))
        session.execute(delete(Span).where(Span.id.in_(span_ids)))
    session.execute(delete(Trace).where(Trace.id.in_(trace_ids)))
    _delete_dev_evals(session)


def _delete_dev_evals(session: Session) -> None:
    run_ids = list(
        session.scalars(select(EvalRun.id).where(EvalRun.project_id == DEV_PROJECT_ID)).all()
    )
    dataset_ids = list(
        session.scalars(
            select(EvalDataset.id).where(EvalDataset.project_id == DEV_PROJECT_ID)
        ).all()
    )
    if run_ids:
        session.execute(delete(EvalJob).where(EvalJob.eval_run_id.in_(run_ids)))
        session.execute(delete(EvalResult).where(EvalResult.eval_run_id.in_(run_ids)))
        session.execute(delete(EvalRun).where(EvalRun.id.in_(run_ids)))
    if dataset_ids:
        session.execute(delete(EvalCase).where(EvalCase.dataset_id.in_(dataset_ids)))
        session.execute(delete(EvalDataset).where(EvalDataset.id.in_(dataset_ids)))


def _delete_extra_api_keys(session: Session) -> None:
    session.execute(
        delete(ApiKey).where(ApiKey.project_id == DEV_PROJECT_ID, ApiKey.id != DEV_API_KEY_ID)
    )


def _delete_dev_audit_logs(session: Session) -> None:
    session.execute(delete(AuditLog).where(AuditLog.project_id == DEV_PROJECT_ID))


def _delete_dev_idempotency_records(session: Session) -> None:
    session.execute(delete(IdempotencyRecord).where(IdempotencyRecord.project_id == DEV_PROJECT_ID))
