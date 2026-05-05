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
