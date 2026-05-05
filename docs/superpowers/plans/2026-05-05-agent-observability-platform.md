# Agent Observability Platform Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the first working release of a React + FastAPI + Postgres observability and evaluation platform for MCP-based Agent systems.

**Architecture:** Use a small monorepo with `apps/web` for the React console, `services/api` for FastAPI, `sdks/python` for instrumentation, and `sdks/ts` for protocol types/client. Runtime events use a span-centric schema; evaluation runs are immutable and use deterministic rule scoring plus a mock judge provider.

**Tech Stack:** React, TypeScript, Vite, pnpm, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, Postgres, uv, pytest, Vitest, Playwright.

---

## File Structure

Create this project structure:

```text
apps/
  web/
    src/
      api/
      components/
      features/
      i18n/
      styles/
      test/
services/
  api/
    src/agentops_api/
      api/
      core/
      db/
      evals/
      schemas/
      services/
    tests/
sdks/
  python/
    src/agentops_sdk/
    tests/
  ts/
    src/
    tests/
docs/
  superpowers/
    specs/
    plans/
```

Responsibilities:

- `services/api/src/agentops_api/api`: HTTP route modules only.
- `services/api/src/agentops_api/schemas`: Pydantic request and response contracts.
- `services/api/src/agentops_api/db`: SQLAlchemy models, session, migrations.
- `services/api/src/agentops_api/services`: trace ingestion and query orchestration.
- `services/api/src/agentops_api/evals`: scoring, judge provider contract, report generation.
- `sdks/python`: Python trace/span builders and ingestion client.
- `sdks/ts`: shared TypeScript protocol types and ingestion client.
- `apps/web/src/features`: page-specific React components.
- `apps/web/src/i18n`: Chinese and English dictionaries plus locale state.

---

### Task 1: Workspace and Local Runtime

**Files:**
- Create: `package.json`
- Create: `pnpm-workspace.yaml`
- Create: `docker-compose.yml`
- Create: `.env.example`
- Create: `README.md`
- Modify: `.gitignore`

- [ ] **Step 1: Write the workspace files**

Create `package.json`:

```json
{
  "name": "agent-observability-platform",
  "private": true,
  "packageManager": "pnpm@10.18.3",
  "scripts": {
    "dev": "pnpm --parallel dev",
    "test": "pnpm -r test",
    "lint": "pnpm -r lint",
    "typecheck": "pnpm -r typecheck",
    "format": "pnpm -r format",
    "verify": "pnpm test && pnpm typecheck"
  },
  "devDependencies": {
    "typescript": "^5.9.3"
  }
}
```

Create `pnpm-workspace.yaml`:

```yaml
packages:
  - "apps/*"
  - "sdks/ts"
```

Create `docker-compose.yml`:

```yaml
services:
  postgres:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: agentops
      POSTGRES_PASSWORD: agentops
      POSTGRES_DB: agentops
    ports:
      - "5432:5432"
    volumes:
      - agentops-postgres:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U agentops -d agentops"]
      interval: 5s
      timeout: 5s
      retries: 10

volumes:
  agentops-postgres:
```

Create `.env.example`:

```env
DATABASE_URL=postgresql+psycopg://agentops:agentops@localhost:5432/agentops
API_HOST=127.0.0.1
API_PORT=8000
WEB_API_BASE_URL=http://127.0.0.1:8000
DEMO_PROJECT_API_KEY=dev_project_key
```

Create `README.md`:

```markdown
# Agent Observability Platform

MCP Agent evaluation and observability platform with full trace capture, Function Calling inspection, and deterministic first-release evaluation reports.

## Local Development

```powershell
Copy-Item .env.example .env
docker compose up -d postgres
uv sync --project services/api
uv run --project services/api pytest
pnpm install
pnpm verify
```

## Apps

- `services/api`: FastAPI backend.
- `apps/web`: React + Vite console.
- `sdks/python`: Python instrumentation SDK.
- `sdks/ts`: TypeScript protocol client.
```

Update `.gitignore` so it includes:

```gitignore
.env
.env.*
!.env.example

.venv/
__pycache__/
.pytest_cache/
.ruff_cache/

node_modules/
dist/
build/
coverage/
playwright-report/
test-results/

.superpowers/

*.log
*.tmp
```

- [ ] **Step 2: Install workspace dependencies**

Run:

```powershell
pnpm install
```

Expected: exit code `0`, `pnpm-lock.yaml` created.

- [ ] **Step 3: Start Postgres**

Run:

```powershell
docker compose up -d postgres
docker compose ps
```

Expected: `postgres` service is `healthy` or `running`.

- [ ] **Step 4: Commit**

```powershell
git add package.json pnpm-workspace.yaml pnpm-lock.yaml docker-compose.yml .env.example README.md .gitignore
git commit -m "chore: scaffold workspace runtime"
```

---

### Task 2: FastAPI Application Skeleton

**Files:**
- Create: `services/api/pyproject.toml`
- Create: `services/api/src/agentops_api/__init__.py`
- Create: `services/api/src/agentops_api/main.py`
- Create: `services/api/src/agentops_api/core/config.py`
- Create: `services/api/src/agentops_api/api/__init__.py`
- Create: `services/api/src/agentops_api/api/health.py`
- Create: `services/api/tests/test_health.py`

- [ ] **Step 1: Write the failing health test**

Create `services/api/tests/test_health.py`:

```python
from fastapi.testclient import TestClient

from agentops_api.main import create_app


def test_health_returns_ok() -> None:
    client = TestClient(create_app())

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "agentops-api"}
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```powershell
uv run --project services/api pytest services/api/tests/test_health.py -v
```

Expected: FAIL because `agentops_api.main` does not exist.

- [ ] **Step 3: Add the API package**

Create `services/api/pyproject.toml`:

```toml
[project]
name = "agentops-api"
version = "0.1.0"
description = "FastAPI backend for MCP Agent observability and evaluation"
requires-python = ">=3.12"
dependencies = [
  "alembic>=1.17.0",
  "fastapi>=0.121.0",
  "httpx>=0.28.0",
  "psycopg[binary]>=3.2.0",
  "pydantic>=2.12.0",
  "pydantic-settings>=2.11.0",
  "sqlalchemy>=2.0.44",
  "uvicorn[standard]>=0.38.0"
]

[dependency-groups]
dev = [
  "pytest>=9.0.0",
  "pytest-cov>=7.0.0",
  "ruff>=0.14.0"
]

[tool.uv]
package = true

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]

[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]
```

Create `services/api/src/agentops_api/__init__.py`:

```python
__all__ = ["__version__"]

__version__ = "0.1.0"
```

Create `services/api/src/agentops_api/core/config.py`:

```python
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://agentops:agentops@localhost:5432/agentops"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    demo_project_api_key: str = "dev_project_key"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

Create `services/api/src/agentops_api/api/__init__.py`:

```python
from fastapi import APIRouter

from agentops_api.api.health import router as health_router


def build_router() -> APIRouter:
    router = APIRouter()
    router.include_router(health_router)
    return router
```

Create `services/api/src/agentops_api/api/health.py`:

```python
from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "agentops-api"}
```

Create `services/api/src/agentops_api/main.py`:

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from agentops_api.api import build_router


def create_app() -> FastAPI:
    app = FastAPI(title="AgentOps Observability API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(build_router())
    return app


app = create_app()
```

- [ ] **Step 4: Run test to verify it passes**

Run:

```powershell
uv run --project services/api pytest services/api/tests/test_health.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add services/api
git commit -m "feat(api): add FastAPI health endpoint"
```

---

### Task 3: Database Models and Migrations

**Files:**
- Create: `services/api/src/agentops_api/db/base.py`
- Create: `services/api/src/agentops_api/db/models.py`
- Create: `services/api/src/agentops_api/db/session.py`
- Create: `services/api/alembic.ini`
- Create: `services/api/migrations/env.py`
- Create: `services/api/migrations/script.py.mako`
- Create: `services/api/migrations/versions/0001_initial_schema.py`
- Create: `services/api/tests/test_models.py`

- [ ] **Step 1: Write the failing model metadata test**

Create `services/api/tests/test_models.py`:

```python
from agentops_api.db.base import Base
from agentops_api.db import models


def test_metadata_contains_core_tables() -> None:
    assert models.Team.__tablename__ == "teams"
    assert {
        "teams",
        "projects",
        "api_keys",
        "traces",
        "spans",
        "tool_calls",
        "mcp_messages",
        "eval_datasets",
        "eval_cases",
        "eval_runs",
        "eval_results",
    }.issubset(Base.metadata.tables.keys())


def test_span_has_trace_and_parent_relationships() -> None:
    span_columns = Base.metadata.tables["spans"].columns

    assert "trace_id" in span_columns
    assert "parent_span_id" in span_columns
    assert "span_type" in span_columns
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```powershell
uv run --project services/api pytest services/api/tests/test_models.py -v
```

Expected: FAIL because `agentops_api.db` does not exist.

- [ ] **Step 3: Add SQLAlchemy base and models**

Create `services/api/src/agentops_api/db/base.py`:

```python
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
```

Create `services/api/src/agentops_api/db/models.py` with declarative models for all tables:

```python
from datetime import datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from agentops_api.db.base import Base


def new_uuid() -> str:
    return str(uuid4())


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Team(TimestampMixin, Base):
    __tablename__ = "teams"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    projects: Mapped[list["Project"]] = relationship(back_populates="team")


class Project(TimestampMixin, Base):
    __tablename__ = "projects"
    __table_args__ = (Index("ix_projects_team_slug", "team_id", "slug", unique=True),)

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    team: Mapped[Team] = relationship(back_populates="projects")


class ApiKey(TimestampMixin, Base):
    __tablename__ = "api_keys"
    __table_args__ = (Index("ix_api_keys_project_key_hash", "project_id", "key_hash", unique=True),)

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    scopes: Mapped[dict] = mapped_column(JSONB, default=dict)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Trace(TimestampMixin, Base):
    __tablename__ = "traces"
    __table_args__ = (Index("ix_traces_project_external", "project_id", "external_id", unique=True),)

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    external_id: Mapped[str] = mapped_column(String(160), nullable=False)
    session_id: Mapped[str | None] = mapped_column(String(160))
    name: Mapped[str] = mapped_column(String(240), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="ok")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    total_tokens: Mapped[int] = mapped_column(default=0)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(12, 6), default=Decimal("0"))
    trace_metadata: Mapped[dict] = mapped_column(JSONB, default=dict)


class Span(TimestampMixin, Base):
    __tablename__ = "spans"
    __table_args__ = (Index("ix_spans_trace_parent", "trace_id", "parent_span_id"),)

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    trace_id: Mapped[str] = mapped_column(ForeignKey("traces.id", ondelete="CASCADE"))
    external_id: Mapped[str] = mapped_column(String(160), nullable=False)
    parent_span_id: Mapped[str | None] = mapped_column(UUID(as_uuid=False))
    span_type: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(240), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="ok")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[int | None]
    input: Mapped[dict] = mapped_column(JSONB, default=dict)
    output: Mapped[dict] = mapped_column(JSONB, default=dict)
    token_usage: Mapped[dict] = mapped_column(JSONB, default=dict)
    cost: Mapped[Decimal] = mapped_column(Numeric(12, 6), default=Decimal("0"))
    error: Mapped[dict | None] = mapped_column(JSONB)
    attributes: Mapped[dict] = mapped_column(JSONB, default=dict)


class ToolCall(TimestampMixin, Base):
    __tablename__ = "tool_calls"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    span_id: Mapped[str] = mapped_column(ForeignKey("spans.id", ondelete="CASCADE"))
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    tool_name: Mapped[str] = mapped_column(String(160), nullable=False)
    arguments: Mapped[dict] = mapped_column(JSONB, default=dict)
    result: Mapped[dict] = mapped_column(JSONB, default=dict)
    validation_status: Mapped[str] = mapped_column(String(40), default="not_checked")


class McpMessage(TimestampMixin, Base):
    __tablename__ = "mcp_messages"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    span_id: Mapped[str] = mapped_column(ForeignKey("spans.id", ondelete="CASCADE"))
    server_name: Mapped[str] = mapped_column(String(160), nullable=False)
    method: Mapped[str] = mapped_column(String(160), nullable=False)
    request: Mapped[dict] = mapped_column(JSONB, default=dict)
    response: Mapped[dict] = mapped_column(JSONB, default=dict)
    protocol_error: Mapped[dict | None] = mapped_column(JSONB)


class EvalDataset(TimestampMixin, Base):
    __tablename__ = "eval_datasets"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    version: Mapped[str] = mapped_column(String(80), nullable=False)
    dataset_metadata: Mapped[dict] = mapped_column(JSONB, default=dict)


class EvalCase(TimestampMixin, Base):
    __tablename__ = "eval_cases"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("eval_datasets.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(240), nullable=False)
    input: Mapped[dict] = mapped_column(JSONB, default=dict)
    expected_tools: Mapped[list] = mapped_column(JSONB, default=list)
    expected_arguments: Mapped[dict] = mapped_column(JSONB, default=dict)
    assertions: Mapped[list] = mapped_column(JSONB, default=list)


class EvalRun(TimestampMixin, Base):
    __tablename__ = "eval_runs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    dataset_id: Mapped[str] = mapped_column(ForeignKey("eval_datasets.id", ondelete="CASCADE"))
    judge_provider: Mapped[str] = mapped_column(String(80), nullable=False)
    judge_version: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="queued")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pass_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"))
    score_summary: Mapped[dict] = mapped_column(JSONB, default=dict)


class EvalResult(TimestampMixin, Base):
    __tablename__ = "eval_results"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    eval_run_id: Mapped[str] = mapped_column(ForeignKey("eval_runs.id", ondelete="CASCADE"))
    eval_case_id: Mapped[str] = mapped_column(ForeignKey("eval_cases.id", ondelete="CASCADE"))
    trace_id: Mapped[str | None] = mapped_column(ForeignKey("traces.id", ondelete="SET NULL"))
    scores: Mapped[dict] = mapped_column(JSONB, default=dict)
    failures: Mapped[list] = mapped_column(JSONB, default=list)
    explanation: Mapped[str] = mapped_column(Text, default="")
```

Create `services/api/src/agentops_api/db/session.py`:

```python
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from agentops_api.core.config import get_settings


def build_engine(database_url: str | None = None):
    return create_engine(database_url or get_settings().database_url, pool_pre_ping=True)


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session
```

Create Alembic files so migrations target `Base.metadata`. The initial migration must create all model tables and the indexes declared above.

- [ ] **Step 4: Run model tests**

Run:

```powershell
uv run --project services/api pytest services/api/tests/test_models.py -v
```

Expected: PASS.

- [ ] **Step 5: Run migrations against local Postgres**

Run:

```powershell
docker compose up -d postgres
uv run --project services/api alembic -c services/api/alembic.ini upgrade head
```

Expected: exit code `0`, migration `0001_initial_schema` applied.

- [ ] **Step 6: Commit**

```powershell
git add services/api
git commit -m "feat(api): add database schema"
```

---

### Task 4: Ingestion Schemas and Batch Trace API

**Files:**
- Create: `services/api/src/agentops_api/schemas/ingestion.py`
- Create: `services/api/src/agentops_api/api/deps.py`
- Create: `services/api/src/agentops_api/api/traces.py`
- Create: `services/api/src/agentops_api/services/ingestion.py`
- Modify: `services/api/src/agentops_api/api/__init__.py`
- Create: `services/api/tests/test_ingestion_api.py`

- [ ] **Step 1: Write failing ingestion API test**

Create `services/api/tests/test_ingestion_api.py`:

```python
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from agentops_api.main import create_app


def test_trace_batch_requires_api_key() -> None:
    client = TestClient(create_app())

    response = client.post("/v1/traces/batch", json={"traces": []})

    assert response.status_code == 401


def test_trace_batch_accepts_valid_payload() -> None:
    client = TestClient(create_app())
    now = datetime(2026, 5, 5, 6, 30, tzinfo=UTC).isoformat()

    payload = {
        "traces": [
            {
                "external_id": "trace_001",
                "session_id": "session_001",
                "name": "weather agent run",
                "status": "ok",
                "started_at": now,
                "ended_at": now,
                "metadata": {"env": "test"},
            }
        ],
        "spans": [
            {
                "external_id": "span_model_001",
                "trace_external_id": "trace_001",
                "parent_span_external_id": None,
                "span_type": "model",
                "name": "gpt model call",
                "status": "ok",
                "started_at": now,
                "ended_at": now,
                "duration_ms": 120,
                "input": {"messages": ["hi"]},
                "output": {"content": "hello"},
                "token_usage": {"input": 10, "output": 4, "total": 14},
                "cost": "0.000140",
                "attributes": {"model": "gpt-test"},
            }
        ],
        "tool_calls": [],
        "mcp_messages": [],
    }

    response = client.post(
        "/v1/traces/batch",
        json=payload,
        headers={"X-API-Key": "dev_project_key", "Idempotency-Key": "batch-001"},
    )

    assert response.status_code == 202
    assert response.json()["accepted"] == {"traces": 1, "spans": 1, "tool_calls": 0, "mcp_messages": 0}
    assert response.json()["rejected"] == []
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```powershell
uv run --project services/api pytest services/api/tests/test_ingestion_api.py -v
```

Expected: FAIL because `/v1/traces/batch` does not exist.

- [ ] **Step 3: Add Pydantic ingestion contracts**

Create `services/api/src/agentops_api/schemas/ingestion.py`:

```python
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SpanType = Literal["session", "model", "tool", "mcp", "langgraph", "eval"]
Status = Literal["ok", "error", "cancelled", "timeout"]


class TraceIn(BaseModel):
    external_id: str = Field(min_length=1, max_length=160)
    session_id: str | None = Field(default=None, max_length=160)
    name: str = Field(min_length=1, max_length=240)
    status: Status = "ok"
    started_at: datetime
    ended_at: datetime | None = None
    metadata: dict = Field(default_factory=dict)


class SpanIn(BaseModel):
    external_id: str = Field(min_length=1, max_length=160)
    trace_external_id: str = Field(min_length=1, max_length=160)
    parent_span_external_id: str | None = None
    span_type: SpanType
    name: str = Field(min_length=1, max_length=240)
    status: Status = "ok"
    started_at: datetime
    ended_at: datetime | None = None
    duration_ms: int | None = Field(default=None, ge=0)
    input: dict = Field(default_factory=dict)
    output: dict = Field(default_factory=dict)
    token_usage: dict = Field(default_factory=dict)
    cost: Decimal = Decimal("0")
    error: dict | None = None
    attributes: dict = Field(default_factory=dict)


class ToolCallIn(BaseModel):
    span_external_id: str
    provider: str
    tool_name: str
    arguments: dict = Field(default_factory=dict)
    result: dict = Field(default_factory=dict)
    validation_status: str = "not_checked"


class McpMessageIn(BaseModel):
    span_external_id: str
    server_name: str
    method: str
    request: dict = Field(default_factory=dict)
    response: dict = Field(default_factory=dict)
    protocol_error: dict | None = None


class TraceBatchIn(BaseModel):
    traces: list[TraceIn] = Field(default_factory=list)
    spans: list[SpanIn] = Field(default_factory=list)
    tool_calls: list[ToolCallIn] = Field(default_factory=list)
    mcp_messages: list[McpMessageIn] = Field(default_factory=list)


class TraceBatchAccepted(BaseModel):
    traces: int
    spans: int
    tool_calls: int
    mcp_messages: int


class TraceBatchOut(BaseModel):
    model_config = ConfigDict(json_encoders={Decimal: str})

    accepted: TraceBatchAccepted
    rejected: list[dict] = Field(default_factory=list)
```

- [ ] **Step 4: Add API key dependency and ingestion route**

Create `services/api/src/agentops_api/api/deps.py`:

```python
from fastapi import Header, HTTPException, status

from agentops_api.core.config import get_settings


def require_project_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> str:
    if not x_api_key or x_api_key != get_settings().demo_project_api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")
    return "demo-project"
```

Create `services/api/src/agentops_api/services/ingestion.py`:

```python
from agentops_api.schemas.ingestion import TraceBatchAccepted, TraceBatchIn, TraceBatchOut


class IngestionService:
    def ingest_batch(self, project_id: str, batch: TraceBatchIn) -> TraceBatchOut:
        return TraceBatchOut(
            accepted=TraceBatchAccepted(
                traces=len(batch.traces),
                spans=len(batch.spans),
                tool_calls=len(batch.tool_calls),
                mcp_messages=len(batch.mcp_messages),
            ),
            rejected=[],
        )
```

Create `services/api/src/agentops_api/api/traces.py`:

```python
from fastapi import APIRouter, Depends, Header, status

from agentops_api.api.deps import require_project_api_key
from agentops_api.schemas.ingestion import TraceBatchIn, TraceBatchOut
from agentops_api.services.ingestion import IngestionService

router = APIRouter(prefix="/v1/traces", tags=["traces"])


@router.post("/batch", status_code=status.HTTP_202_ACCEPTED, response_model=TraceBatchOut)
def ingest_trace_batch(
    batch: TraceBatchIn,
    project_id: str = Depends(require_project_api_key),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> TraceBatchOut:
    _ = idempotency_key
    return IngestionService().ingest_batch(project_id, batch)
```

Modify `services/api/src/agentops_api/api/__init__.py`:

```python
from fastapi import APIRouter

from agentops_api.api.health import router as health_router
from agentops_api.api.traces import router as traces_router


def build_router() -> APIRouter:
    router = APIRouter()
    router.include_router(health_router)
    router.include_router(traces_router)
    return router
```

- [ ] **Step 5: Run ingestion tests**

Run:

```powershell
uv run --project services/api pytest services/api/tests/test_ingestion_api.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```powershell
git add services/api
git commit -m "feat(api): add trace batch ingestion contract"
```

---

### Task 5: Demo Data, Trace Queries, and Metrics

**Files:**
- Create: `services/api/src/agentops_api/services/demo_data.py`
- Create: `services/api/src/agentops_api/schemas/traces.py`
- Modify: `services/api/src/agentops_api/api/traces.py`
- Create: `services/api/src/agentops_api/api/metrics.py`
- Modify: `services/api/src/agentops_api/api/__init__.py`
- Create: `services/api/tests/test_trace_queries.py`

- [ ] **Step 1: Write failing query tests**

Create `services/api/tests/test_trace_queries.py`:

```python
from fastapi.testclient import TestClient

from agentops_api.main import create_app


def test_trace_list_returns_demo_traces() -> None:
    client = TestClient(create_app())

    response = client.get("/v1/traces")

    assert response.status_code == 200
    body = response.json()
    assert body["items"][0]["name"] == "Refund assistant MCP run"
    assert body["items"][0]["status"] == "error"


def test_trace_detail_includes_spans_and_tool_calls() -> None:
    client = TestClient(create_app())

    response = client.get("/v1/traces/trace_demo_001")

    assert response.status_code == 200
    body = response.json()
    assert body["trace"]["external_id"] == "trace_demo_001"
    assert any(span["span_type"] == "tool" for span in body["spans"])
    assert body["tool_calls"][0]["tool_name"] == "lookup_order"


def test_metrics_summary_returns_cost_and_error_rate() -> None:
    client = TestClient(create_app())

    response = client.get("/v1/metrics/summary")

    assert response.status_code == 200
    body = response.json()
    assert body["trace_count"] >= 3
    assert body["error_rate"] > 0
    assert body["total_cost"] > 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
uv run --project services/api pytest services/api/tests/test_trace_queries.py -v
```

Expected: FAIL because query routes do not exist.

- [ ] **Step 3: Add demo data service**

Create `services/api/src/agentops_api/services/demo_data.py` with deterministic dictionaries:

```python
DEMO_TRACES = [
    {
        "id": "trace_demo_001",
        "external_id": "trace_demo_001",
        "name": "Refund assistant MCP run",
        "status": "error",
        "started_at": "2026-05-05T06:20:00Z",
        "ended_at": "2026-05-05T06:20:07Z",
        "duration_ms": 7020,
        "total_tokens": 1840,
        "total_cost": 0.0184,
        "model": "gpt-4.1-mini",
        "tool_count": 3,
        "error_reason": "tool_result_usage failed",
    },
    {
        "id": "trace_demo_002",
        "external_id": "trace_demo_002",
        "name": "Calendar planning LangGraph run",
        "status": "ok",
        "started_at": "2026-05-05T06:24:00Z",
        "ended_at": "2026-05-05T06:24:04Z",
        "duration_ms": 4200,
        "total_tokens": 1220,
        "total_cost": 0.0122,
        "model": "gpt-4.1-mini",
        "tool_count": 2,
        "error_reason": None,
    },
    {
        "id": "trace_demo_003",
        "external_id": "trace_demo_003",
        "name": "Knowledge search function call",
        "status": "ok",
        "started_at": "2026-05-05T06:29:00Z",
        "ended_at": "2026-05-05T06:29:03Z",
        "duration_ms": 3180,
        "total_tokens": 980,
        "total_cost": 0.0098,
        "model": "gpt-4.1-nano",
        "tool_count": 1,
        "error_reason": None,
    },
]

DEMO_SPANS = {
    "trace_demo_001": [
        {"id": "span_001", "parent_id": None, "span_type": "model", "name": "plan refund response", "status": "ok", "duration_ms": 1180},
        {"id": "span_002", "parent_id": "span_001", "span_type": "tool", "name": "lookup_order", "status": "ok", "duration_ms": 820},
        {"id": "span_003", "parent_id": "span_001", "span_type": "mcp", "name": "orders.read", "status": "ok", "duration_ms": 290},
        {"id": "span_004", "parent_id": "span_001", "span_type": "model", "name": "final answer", "status": "error", "duration_ms": 4730},
    ]
}

DEMO_TOOL_CALLS = {
    "trace_demo_001": [
        {
            "span_id": "span_002",
            "provider": "openai",
            "tool_name": "lookup_order",
            "arguments": {"order_id": "A-10045"},
            "result": {"status": "delivered", "refund_window": False},
            "validation_status": "valid",
        }
    ]
}


def get_demo_traces() -> list[dict]:
    return DEMO_TRACES


def get_demo_trace(trace_id: str) -> dict | None:
    return next((trace for trace in DEMO_TRACES if trace["id"] == trace_id), None)
```

- [ ] **Step 4: Add trace and metrics routes**

Create Pydantic response schemas in `services/api/src/agentops_api/schemas/traces.py`, then implement:

```python
@router.get("", response_model=TraceListOut)
def list_traces() -> TraceListOut:
    return TraceListOut(items=get_demo_traces())


@router.get("/{trace_id}", response_model=TraceDetailOut)
def get_trace_detail(trace_id: str) -> TraceDetailOut:
    trace = get_demo_trace(trace_id)
    if trace is None:
        raise HTTPException(status_code=404, detail="Trace not found")
    return TraceDetailOut(
        trace=trace,
        spans=DEMO_SPANS.get(trace_id, []),
        tool_calls=DEMO_TOOL_CALLS.get(trace_id, []),
        mcp_messages=[],
    )
```

Create `services/api/src/agentops_api/api/metrics.py`:

```python
from fastapi import APIRouter

from agentops_api.services.demo_data import get_demo_traces

router = APIRouter(prefix="/v1/metrics", tags=["metrics"])


@router.get("/summary")
def metrics_summary() -> dict:
    traces = get_demo_traces()
    trace_count = len(traces)
    error_count = sum(1 for trace in traces if trace["status"] != "ok")
    total_cost = sum(float(trace["total_cost"]) for trace in traces)
    avg_duration_ms = int(sum(int(trace["duration_ms"]) for trace in traces) / trace_count)
    return {
        "trace_count": trace_count,
        "error_rate": round(error_count / trace_count, 4),
        "total_cost": round(total_cost, 6),
        "avg_duration_ms": avg_duration_ms,
        "total_tokens": sum(int(trace["total_tokens"]) for trace in traces),
    }
```

- [ ] **Step 5: Run query tests**

Run:

```powershell
uv run --project services/api pytest services/api/tests/test_trace_queries.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```powershell
git add services/api
git commit -m "feat(api): add demo trace query endpoints"
```

---

### Task 6: Evaluation Engine and Report API

**Files:**
- Create: `services/api/src/agentops_api/evals/scoring.py`
- Create: `services/api/src/agentops_api/evals/judge.py`
- Create: `services/api/src/agentops_api/services/eval_data.py`
- Create: `services/api/src/agentops_api/api/evals.py`
- Modify: `services/api/src/agentops_api/api/__init__.py`
- Create: `services/api/tests/test_eval_engine.py`
- Create: `services/api/tests/test_eval_api.py`

- [ ] **Step 1: Write failing scoring tests**

Create `services/api/tests/test_eval_engine.py`:

```python
from agentops_api.evals.scoring import score_case
from agentops_api.evals.judge import MockJudgeProvider


def test_score_case_passes_when_tool_and_arguments_match() -> None:
    case = {
        "expected_tools": ["lookup_order"],
        "expected_arguments": {"lookup_order": {"order_id": "A-10045"}},
        "assertions": [{"kind": "max_latency_ms", "value": 8000}],
    }
    trace_detail = {
        "trace": {"duration_ms": 7020, "status": "ok"},
        "tool_calls": [{"tool_name": "lookup_order", "arguments": {"order_id": "A-10045"}}],
    }

    result = score_case(case, trace_detail, MockJudgeProvider())

    assert result["passed"] is True
    assert result["scores"]["tool_selection"] == 1.0
    assert result["scores"]["argument_correctness"] == 1.0


def test_score_case_reports_wrong_arguments() -> None:
    case = {
        "expected_tools": ["lookup_order"],
        "expected_arguments": {"lookup_order": {"order_id": "A-10045"}},
        "assertions": [],
    }
    trace_detail = {
        "trace": {"duration_ms": 1000, "status": "ok"},
        "tool_calls": [{"tool_name": "lookup_order", "arguments": {"order_id": "B-90000"}}],
    }

    result = score_case(case, trace_detail, MockJudgeProvider())

    assert result["passed"] is False
    assert "argument_correctness" in result["failures"][0]["dimension"]
```

- [ ] **Step 2: Run scoring tests to verify they fail**

Run:

```powershell
uv run --project services/api pytest services/api/tests/test_eval_engine.py -v
```

Expected: FAIL because `agentops_api.evals` does not exist.

- [ ] **Step 3: Implement judge and scoring**

Create `services/api/src/agentops_api/evals/judge.py`:

```python
from typing import Protocol


class JudgeProvider(Protocol):
    name: str
    version: str

    def score_task_completion(self, case: dict, trace_detail: dict) -> tuple[float, str]:
        raise NotImplementedError


class MockJudgeProvider:
    name = "mock"
    version = "deterministic-v1"

    def score_task_completion(self, case: dict, trace_detail: dict) -> tuple[float, str]:
        trace_status = trace_detail.get("trace", {}).get("status")
        if trace_status == "ok":
            return 1.0, "Trace completed without runtime error."
        return 0.0, "Trace did not complete cleanly."
```

Create `services/api/src/agentops_api/evals/scoring.py`:

```python
from agentops_api.evals.judge import JudgeProvider


DIMENSIONS = [
    "tool_selection",
    "argument_correctness",
    "tool_result_usage",
    "task_completion",
    "runtime_health",
]


def score_case(case: dict, trace_detail: dict, judge: JudgeProvider) -> dict:
    tool_calls = trace_detail.get("tool_calls", [])
    expected_tools = case.get("expected_tools", [])
    expected_arguments = case.get("expected_arguments", {})
    actual_tool_names = [call.get("tool_name") for call in tool_calls]

    failures: list[dict] = []
    scores = {dimension: 1.0 for dimension in DIMENSIONS}

    missing_tools = [tool for tool in expected_tools if tool not in actual_tool_names]
    if missing_tools:
        scores["tool_selection"] = 0.0
        failures.append({"dimension": "tool_selection", "message": f"Missing tools: {missing_tools}"})

    for tool_name, expected_args in expected_arguments.items():
        actual = next((call for call in tool_calls if call.get("tool_name") == tool_name), None)
        if actual is None or actual.get("arguments") != expected_args:
            scores["argument_correctness"] = 0.0
            failures.append(
                {
                    "dimension": "argument_correctness",
                    "message": f"Arguments for {tool_name} did not match expected values.",
                }
            )

    trace = trace_detail.get("trace", {})
    for assertion in case.get("assertions", []):
        if assertion.get("kind") == "max_latency_ms" and trace.get("duration_ms", 0) > assertion["value"]:
            scores["runtime_health"] = 0.0
            failures.append({"dimension": "runtime_health", "message": "Trace exceeded latency budget."})

    task_score, explanation = judge.score_task_completion(case, trace_detail)
    scores["task_completion"] = task_score
    if task_score < 1.0:
        failures.append({"dimension": "task_completion", "message": explanation})

    total_score = sum(scores.values()) / len(scores)
    return {
        "passed": not failures,
        "scores": scores,
        "total_score": round(total_score, 4),
        "failures": failures,
        "explanation": explanation,
        "judge_provider": judge.name,
        "judge_version": judge.version,
    }
```

- [ ] **Step 4: Add eval report API test and implementation**

Create `services/api/tests/test_eval_api.py`:

```python
from fastapi.testclient import TestClient

from agentops_api.main import create_app


def test_eval_report_returns_scores_and_trace_links() -> None:
    client = TestClient(create_app())

    response = client.get("/v1/eval-runs/eval_run_demo_001")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == "eval_run_demo_001"
    assert body["judge_provider"] == "mock"
    assert body["results"][0]["trace_id"] == "trace_demo_001"
    assert "tool_selection" in body["results"][0]["scores"]
```

Create `services/api/src/agentops_api/services/eval_data.py` and `services/api/src/agentops_api/api/evals.py` with a deterministic demo eval run that scores `trace_demo_001`.

- [ ] **Step 5: Run eval tests**

Run:

```powershell
uv run --project services/api pytest services/api/tests/test_eval_engine.py services/api/tests/test_eval_api.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```powershell
git add services/api
git commit -m "feat(api): add deterministic evaluation reports"
```

---

### Task 7: Python SDK Trace Builder and Client

**Files:**
- Create: `sdks/python/pyproject.toml`
- Create: `sdks/python/src/agentops_sdk/__init__.py`
- Create: `sdks/python/src/agentops_sdk/client.py`
- Create: `sdks/python/src/agentops_sdk/tracing.py`
- Create: `sdks/python/tests/test_tracing.py`
- Create: `sdks/python/tests/test_client.py`

- [ ] **Step 1: Write failing SDK tests**

Create `sdks/python/tests/test_tracing.py`:

```python
from agentops_sdk import TraceRecorder


def test_trace_recorder_builds_batch_payload() -> None:
    recorder = TraceRecorder()

    with recorder.start_trace(name="demo", external_id="trace_sdk_001") as trace:
        with trace.start_model_span(name="model", external_id="span_sdk_001") as span:
            span.set_token_usage(input_tokens=10, output_tokens=5)

    payload = recorder.to_batch()

    assert payload["traces"][0]["external_id"] == "trace_sdk_001"
    assert payload["spans"][0]["span_type"] == "model"
    assert payload["spans"][0]["token_usage"] == {"input": 10, "output": 5, "total": 15}
```

- [ ] **Step 2: Run SDK test to verify it fails**

Run:

```powershell
uv run --project sdks/python pytest sdks/python/tests/test_tracing.py -v
```

Expected: FAIL because `agentops_sdk` does not exist.

- [ ] **Step 3: Implement SDK tracing**

Create `sdks/python/pyproject.toml`:

```toml
[project]
name = "agentops-sdk"
version = "0.1.0"
description = "Python SDK for Agent trace instrumentation"
requires-python = ">=3.12"
dependencies = ["httpx>=0.28.0"]

[dependency-groups]
dev = ["pytest>=9.0.0", "ruff>=0.14.0"]

[tool.uv]
package = true

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
```

Create `sdks/python/src/agentops_sdk/__init__.py`:

```python
from agentops_sdk.client import AgentOpsClient
from agentops_sdk.tracing import TraceRecorder

__all__ = ["AgentOpsClient", "TraceRecorder"]
```

Create `sdks/python/src/agentops_sdk/tracing.py` with `TraceRecorder`, `TraceContext`, and `SpanContext` context managers that build the ingestion batch schema.

Create `sdks/python/src/agentops_sdk/client.py`:

```python
import httpx


class AgentOpsClient:
    def __init__(self, base_url: str, api_key: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    def ingest_batch(self, payload: dict, idempotency_key: str | None = None) -> dict:
        headers = {"X-API-Key": self.api_key}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        response = httpx.post(f"{self.base_url}/v1/traces/batch", json=payload, headers=headers, timeout=10)
        response.raise_for_status()
        return response.json()
```

- [ ] **Step 4: Run SDK tests**

Run:

```powershell
uv run --project sdks/python pytest sdks/python/tests -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add sdks/python
git commit -m "feat(sdk-python): add trace recorder and ingestion client"
```

---

### Task 8: TypeScript Protocol Client

**Files:**
- Create: `sdks/ts/package.json`
- Create: `sdks/ts/tsconfig.json`
- Create: `sdks/ts/vitest.config.ts`
- Create: `sdks/ts/src/index.ts`
- Create: `sdks/ts/tests/client.test.ts`

- [ ] **Step 1: Write failing TS client test**

Create `sdks/ts/tests/client.test.ts`:

```ts
import { describe, expect, it, vi } from "vitest";
import { AgentOpsClient } from "../src";

describe("AgentOpsClient", () => {
  it("posts a trace batch with api key headers", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ accepted: { traces: 1, spans: 0, tool_calls: 0, mcp_messages: 0 }, rejected: [] })
    });
    const client = new AgentOpsClient({ baseUrl: "http://api.test", apiKey: "key", fetchImpl: fetchMock });

    const result = await client.ingestBatch({ traces: [], spans: [], tool_calls: [], mcp_messages: [] });

    expect(result.accepted.traces).toBe(1);
    expect(fetchMock).toHaveBeenCalledWith(
      "http://api.test/v1/traces/batch",
      expect.objectContaining({
        method: "POST",
        headers: expect.objectContaining({ "X-API-Key": "key" })
      })
    );
  });
});
```

- [ ] **Step 2: Run TS client test to verify it fails**

Run:

```powershell
pnpm --filter @agentops/sdk-ts test
```

Expected: FAIL because the package does not exist.

- [ ] **Step 3: Implement TS SDK package**

Create `sdks/ts/package.json`:

```json
{
  "name": "@agentops/sdk-ts",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "main": "dist/index.js",
  "types": "dist/index.d.ts",
  "scripts": {
    "test": "vitest run",
    "typecheck": "tsc --noEmit",
    "lint": "tsc --noEmit",
    "format": "prettier --check ."
  },
  "devDependencies": {
    "vitest": "^4.0.0"
  }
}
```

Create `sdks/ts/src/index.ts` with exported ingestion types and `AgentOpsClient`.

- [ ] **Step 4: Run TS SDK tests**

Run:

```powershell
pnpm --filter @agentops/sdk-ts test
pnpm --filter @agentops/sdk-ts typecheck
```

Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add sdks/ts package.json pnpm-lock.yaml
git commit -m "feat(sdk-ts): add protocol ingestion client"
```

---

### Task 9: React App Scaffold, API Client, and I18n

**Files:**
- Create: `apps/web/package.json`
- Create: `apps/web/index.html`
- Create: `apps/web/tsconfig.json`
- Create: `apps/web/vite.config.ts`
- Create: `apps/web/src/main.tsx`
- Create: `apps/web/src/App.tsx`
- Create: `apps/web/src/api/client.ts`
- Create: `apps/web/src/i18n/dictionaries.ts`
- Create: `apps/web/src/i18n/useLocale.tsx`
- Create: `apps/web/src/test/i18n.test.tsx`

- [ ] **Step 1: Write failing i18n test**

Create `apps/web/src/test/i18n.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LocaleProvider, useLocale } from "../i18n/useLocale";

function Probe() {
  const { locale, t, setLocale } = useLocale();
  return (
    <div>
      <span>{locale}</span>
      <button onClick={() => setLocale("en")}>{t("language.english")}</button>
    </div>
  );
}

describe("LocaleProvider", () => {
  it("renders Chinese by default and switches to English", async () => {
    render(
      <LocaleProvider>
        <Probe />
      </LocaleProvider>
    );

    expect(screen.getByText("zh")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "EN" })).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```powershell
pnpm --filter @agentops/web test -- --run src/test/i18n.test.tsx
```

Expected: FAIL because `@agentops/web` does not exist.

- [ ] **Step 3: Scaffold React app**

Create React Vite package with dependencies:

```json
{
  "name": "@agentops/web",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite --host 127.0.0.1 --port 5173",
    "build": "tsc -b && vite build",
    "preview": "vite preview --host 127.0.0.1 --port 4173",
    "test": "vitest run",
    "typecheck": "tsc --noEmit",
    "lint": "tsc --noEmit",
    "format": "prettier --check ."
  },
  "dependencies": {
    "@vitejs/plugin-react": "^5.0.0",
    "lucide-react": "^0.552.0",
    "react": "^19.2.0",
    "react-dom": "^19.2.0",
    "recharts": "^3.3.0"
  },
  "devDependencies": {
    "@testing-library/jest-dom": "^6.9.0",
    "@testing-library/react": "^16.3.0",
    "@types/react": "^19.2.0",
    "@types/react-dom": "^19.2.0",
    "jsdom": "^27.1.0",
    "vite": "^7.2.0",
    "vitest": "^4.0.0"
  }
}
```

Create `apps/web/src/i18n/dictionaries.ts` with Chinese and English keys for nav, filters, metrics, trace table, trace detail, eval report, and settings. Create `apps/web/src/i18n/useLocale.tsx` with local-storage persistence under key `agentops.locale`.

- [ ] **Step 4: Run i18n tests**

Run:

```powershell
pnpm install
pnpm --filter @agentops/web test -- --run src/test/i18n.test.tsx
```

Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add apps/web package.json pnpm-lock.yaml
git commit -m "feat(web): scaffold React app with i18n"
```

---

### Task 10: Premium Console Shell and Overview

**Files:**
- Create: `apps/web/src/styles/tokens.css`
- Create: `apps/web/src/styles/global.css`
- Create: `apps/web/src/components/AppShell.tsx`
- Create: `apps/web/src/components/LanguageSwitch.tsx`
- Create: `apps/web/src/features/overview/OverviewPage.tsx`
- Modify: `apps/web/src/App.tsx`
- Create: `apps/web/src/test/app-shell.test.tsx`

- [ ] **Step 1: Write failing shell test**

Create `apps/web/src/test/app-shell.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LocaleProvider } from "../i18n/useLocale";
import App from "../App";

describe("App shell", () => {
  it("renders the console navigation and language switcher", () => {
    render(
      <LocaleProvider>
        <App />
      </LocaleProvider>
    );

    expect(screen.getByText("AgentOps")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "中文" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "EN" })).toBeInTheDocument();
    expect(screen.getByText("Trace")).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run shell test to verify it fails**

Run:

```powershell
pnpm --filter @agentops/web test -- --run src/test/app-shell.test.tsx
```

Expected: FAIL because shell components do not exist.

- [ ] **Step 3: Implement visual tokens and shell**

Create `apps/web/src/styles/tokens.css`:

```css
:root {
  color-scheme: light;
  --bg: #f7f9fb;
  --surface: #ffffff;
  --surface-subtle: #f1f5f8;
  --text: #111827;
  --muted: #667085;
  --border: #d9e2ea;
  --accent: #0f766e;
  --accent-strong: #115e59;
  --success: #15803d;
  --warning: #b7791f;
  --danger: #b42318;
  --radius: 8px;
  --shadow-soft: 0 10px 30px rgba(15, 23, 42, 0.06);
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}
```

Create `global.css` with reset, stable layout dimensions, button typography, table typography, focus states, and responsive constraints. Implement `AppShell` using fixed sidebar, command bar, project switcher, search field, time range control, status filter, and `LanguageSwitch`.

- [ ] **Step 4: Run shell tests and typecheck**

Run:

```powershell
pnpm --filter @agentops/web test -- --run src/test/app-shell.test.tsx
pnpm --filter @agentops/web typecheck
```

Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add apps/web
git commit -m "feat(web): add premium console shell"
```

---

### Task 11: Trace List and Trace Detail UI

**Files:**
- Create: `apps/web/src/features/traces/TraceListPage.tsx`
- Create: `apps/web/src/features/traces/TraceDetailPage.tsx`
- Create: `apps/web/src/features/traces/SpanWaterfall.tsx`
- Create: `apps/web/src/features/traces/TraceInspector.tsx`
- Modify: `apps/web/src/api/client.ts`
- Modify: `apps/web/src/App.tsx`
- Create: `apps/web/src/test/traces.test.tsx`

- [ ] **Step 1: Write failing trace UI test**

Create `apps/web/src/test/traces.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LocaleProvider } from "../i18n/useLocale";
import { TraceListPage } from "../features/traces/TraceListPage";

describe("TraceListPage", () => {
  it("renders trace rows with status and cost", async () => {
    render(
      <LocaleProvider>
        <TraceListPage />
      </LocaleProvider>
    );

    expect(await screen.findByText("Refund assistant MCP run")).toBeInTheDocument();
    expect(screen.getByText("$0.0184")).toBeInTheDocument();
    expect(screen.getByText("error")).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```powershell
pnpm --filter @agentops/web test -- --run src/test/traces.test.tsx
```

Expected: FAIL because trace components do not exist.

- [ ] **Step 3: Implement trace pages**

Implement:

- `TraceListPage`: filter row, dense table, status chips, cost and duration formatting.
- `TraceDetailPage`: selected trace summary, `SpanWaterfall`, and `TraceInspector`.
- `SpanWaterfall`: stable row height, parent indentation, duration bars, semantic status color.
- `TraceInspector`: tabs for JSON input/output, token/cost, MCP request/response, and error stack.

Use the local API client functions:

```ts
export async function getTraces(): Promise<TraceListResponse> {
  const response = await fetch(`${API_BASE_URL}/v1/traces`);
  if (!response.ok) throw new Error("Failed to load traces");
  return response.json();
}

export async function getTraceDetail(traceId: string): Promise<TraceDetailResponse> {
  const response = await fetch(`${API_BASE_URL}/v1/traces/${traceId}`);
  if (!response.ok) throw new Error("Failed to load trace detail");
  return response.json();
}
```

- [ ] **Step 4: Run trace UI tests**

Run:

```powershell
pnpm --filter @agentops/web test -- --run src/test/traces.test.tsx
pnpm --filter @agentops/web typecheck
```

Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add apps/web
git commit -m "feat(web): add trace explorer views"
```

---

### Task 12: Evaluation, Tool, Cost, and Error Pages

**Files:**
- Create: `apps/web/src/features/evals/EvaluationReportPage.tsx`
- Create: `apps/web/src/features/tools/ToolsPage.tsx`
- Create: `apps/web/src/features/costs/CostsPage.tsx`
- Create: `apps/web/src/features/errors/ErrorsPage.tsx`
- Create: `apps/web/src/features/settings/SettingsPage.tsx`
- Modify: `apps/web/src/App.tsx`
- Modify: `apps/web/src/i18n/dictionaries.ts`
- Create: `apps/web/src/test/eval-report.test.tsx`

- [ ] **Step 1: Write failing evaluation report test**

Create `apps/web/src/test/eval-report.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LocaleProvider } from "../i18n/useLocale";
import { EvaluationReportPage } from "../features/evals/EvaluationReportPage";

describe("EvaluationReportPage", () => {
  it("renders score breakdown and linked trace", async () => {
    render(
      <LocaleProvider>
        <EvaluationReportPage />
      </LocaleProvider>
    );

    expect(await screen.findByText("eval_run_demo_001")).toBeInTheDocument();
    expect(screen.getByText("tool_selection")).toBeInTheDocument();
    expect(screen.getByText("trace_demo_001")).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```powershell
pnpm --filter @agentops/web test -- --run src/test/eval-report.test.tsx
```

Expected: FAIL because eval report page does not exist.

- [ ] **Step 3: Implement report and supporting pages**

Implement:

- `EvaluationReportPage`: score cards, dimension breakdown, failure list, case table, trace links.
- `ToolsPage`: aggregate from demo traces/tool calls until persisted aggregate API exists.
- `CostsPage`: model cost and token trends using Recharts with restrained colors.
- `ErrorsPage`: grouped error reasons from trace rows.
- `SettingsPage`: team name, project slug, API key display with masked key.

All page labels must use `t(key)` from dictionaries. Do not hard-code Chinese or English UI labels inside components except machine values from API payloads.

- [ ] **Step 4: Run tests**

Run:

```powershell
pnpm --filter @agentops/web test -- --run src/test/eval-report.test.tsx
pnpm --filter @agentops/web typecheck
```

Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add apps/web
git commit -m "feat(web): add evaluation and operations pages"
```

---

### Task 13: End-to-End Seed Flow and Browser Verification

**Files:**
- Create: `apps/web/playwright.config.ts`
- Create: `apps/web/e2e/console.spec.ts`
- Modify: `apps/web/package.json`
- Modify: `package.json`

- [ ] **Step 1: Write failing Playwright test**

Create `apps/web/e2e/console.spec.ts`:

```ts
import { expect, test } from "@playwright/test";

test("console shows overview, traces, language switcher, and eval report", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByText("AgentOps")).toBeVisible();
  await expect(page.getByRole("button", { name: "中文" })).toBeVisible();
  await expect(page.getByRole("button", { name: "EN" })).toBeVisible();
  await expect(page.getByText("Refund assistant MCP run")).toBeVisible();

  await page.getByText("Evaluations").click();
  await expect(page.getByText("eval_run_demo_001")).toBeVisible();
});
```

- [ ] **Step 2: Add Playwright configuration**

Create `apps/web/playwright.config.ts`:

```ts
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  webServer: {
    command: "pnpm dev",
    url: "http://127.0.0.1:5173",
    reuseExistingServer: true,
    timeout: 120_000
  },
  use: {
    baseURL: "http://127.0.0.1:5173",
    trace: "on-first-retry"
  },
  projects: [
    { name: "chromium", use: devices["Desktop Chrome"] },
    { name: "mobile", use: devices["Pixel 7"] }
  ]
});
```

Add scripts:

```json
{
  "e2e": "playwright test",
  "e2e:headed": "playwright test --headed"
}
```

- [ ] **Step 3: Run full local stack**

Run terminal 1:

```powershell
uv run --project services/api uvicorn agentops_api.main:app --app-dir services/api/src --host 127.0.0.1 --port 8000
```

Run terminal 2:

```powershell
pnpm --filter @agentops/web e2e
```

Expected: PASS on desktop and mobile projects.

- [ ] **Step 4: Capture verification screenshots**

Run:

```powershell
pnpm --filter @agentops/web e2e -- --update-snapshots
```

Expected: screenshots or Playwright report artifacts show nonblank console, readable text, no major overlap, and working language switcher.

- [ ] **Step 5: Commit**

```powershell
git add apps/web package.json pnpm-lock.yaml
git commit -m "test(web): add console browser verification"
```

---

### Task 14: Final Verification and Documentation

**Files:**
- Modify: `README.md`
- Create: `docs/local-development.md`

- [ ] **Step 1: Update local development docs**

Create `docs/local-development.md`:

```markdown
# Local Development

## Prerequisites

- Node.js 24+
- pnpm 10+
- Python 3.12+
- uv
- Docker Desktop or a compatible Docker runtime

## Start Services

```powershell
Copy-Item .env.example .env
docker compose up -d postgres
uv run --project services/api alembic -c services/api/alembic.ini upgrade head
uv run --project services/api uvicorn agentops_api.main:app --app-dir services/api/src --host 127.0.0.1 --port 8000
pnpm --filter @agentops/web dev
```

Open `http://127.0.0.1:5173`.

## Verify

```powershell
uv run --project services/api pytest
uv run --project sdks/python pytest
pnpm test
pnpm typecheck
pnpm --filter @agentops/web e2e
```
```

- [ ] **Step 2: Run backend tests**

Run:

```powershell
uv run --project services/api pytest
```

Expected: PASS.

- [ ] **Step 3: Run Python SDK tests**

Run:

```powershell
uv run --project sdks/python pytest
```

Expected: PASS.

- [ ] **Step 4: Run frontend and TS SDK checks**

Run:

```powershell
pnpm test
pnpm typecheck
```

Expected: PASS.

- [ ] **Step 5: Run browser verification**

Run:

```powershell
pnpm --filter @agentops/web e2e
```

Expected: PASS for Chromium desktop and mobile.

- [ ] **Step 6: Final commit**

```powershell
git add README.md docs/local-development.md
git commit -m "docs: add local development guide"
```

---

## Self-Review Checklist

- Spec coverage:
  - React + Vite console: Tasks 9-13.
  - FastAPI backend: Tasks 2-6.
  - Postgres schema: Task 3.
  - Python SDK: Task 7.
  - TS SDK: Task 8.
  - Trace list/detail and metrics: Tasks 5, 10, 11.
  - Evaluation reports with mock judge: Tasks 6 and 12.
  - Chinese / English switcher: Tasks 9 and 10.
  - Simple premium console visual direction: Tasks 10-13.
- No unresolved implementation gaps are intentionally left in this plan.
- First implementation keeps eval runs synchronous and uses deterministic demo data until persistence is wired into query services.
