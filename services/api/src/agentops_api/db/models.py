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
    __table_args__ = (
        Index("ix_api_keys_project_key_hash", "project_id", "key_hash", unique=True),
        Index("ix_api_keys_key_hash", "key_hash", unique=True),
        Index("ix_api_keys_key_prefix", "key_prefix"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    key_prefix: Mapped[str | None] = mapped_column(String(32))
    scopes: Mapped[dict] = mapped_column(JSONB, default=dict)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"
    __table_args__ = (
        Index(
            "ix_idempotency_project_endpoint_key",
            "project_id",
            "endpoint",
            "idempotency_key",
            unique=True,
        ),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False)
    endpoint: Mapped[str] = mapped_column(String(160), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    response_body: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Trace(TimestampMixin, Base):
    __tablename__ = "traces"
    __table_args__ = (
        Index("ix_traces_project_external", "project_id", "external_id", unique=True),
        Index("ix_traces_project_started", "project_id", "started_at", "id"),
        Index("ix_traces_project_status_started", "project_id", "status", "started_at"),
        Index("ix_traces_project_session_started", "project_id", "session_id", "started_at"),
    )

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
    __table_args__ = (
        Index("ix_spans_trace_parent", "trace_id", "parent_span_id"),
        Index("ix_spans_trace_external", "trace_id", "external_id", unique=True),
    )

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
    __table_args__ = (Index("ix_tool_calls_tool_name", "tool_name"),)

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


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_project_created", "project_id", "created_at"),
        Index("ix_audit_logs_project_action", "project_id", "action"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    api_key_id: Mapped[str | None] = mapped_column(ForeignKey("api_keys.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_type: Mapped[str | None] = mapped_column(String(80))
    resource_id: Mapped[str | None] = mapped_column(String(160))
    ip_address: Mapped[str | None] = mapped_column(String(80))
    user_agent: Mapped[str | None] = mapped_column(Text)
    audit_metadata: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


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
    run_metadata: Mapped[dict] = mapped_column(JSONB, default=dict)


class EvalJob(TimestampMixin, Base):
    __tablename__ = "eval_jobs"
    __table_args__ = (
        Index("ix_eval_jobs_run", "eval_run_id", unique=True),
        Index("ix_eval_jobs_claim", "status", "available_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    eval_run_id: Mapped[str] = mapped_column(ForeignKey("eval_runs.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="queued")
    job_payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    attempts: Mapped[int] = mapped_column(default=0)
    max_attempts: Mapped[int] = mapped_column(default=3)
    timeout_seconds: Mapped[int] = mapped_column(default=1_800)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    locked_by: Mapped[str | None] = mapped_column(String(160))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)


class EvalResult(TimestampMixin, Base):
    __tablename__ = "eval_results"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    eval_run_id: Mapped[str] = mapped_column(ForeignKey("eval_runs.id", ondelete="CASCADE"))
    eval_case_id: Mapped[str] = mapped_column(ForeignKey("eval_cases.id", ondelete="CASCADE"))
    trace_id: Mapped[str | None] = mapped_column(ForeignKey("traces.id", ondelete="SET NULL"))
    scores: Mapped[dict] = mapped_column(JSONB, default=dict)
    failures: Mapped[list] = mapped_column(JSONB, default=list)
    explanation: Mapped[str] = mapped_column(Text, default="")
    output: Mapped[dict] = mapped_column(JSONB, default=dict)
    judge_prompt: Mapped[str] = mapped_column(Text, default="")
    judge_response: Mapped[dict] = mapped_column(JSONB, default=dict)
