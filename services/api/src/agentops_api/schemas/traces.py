from pydantic import BaseModel, Field


class TraceListOut(BaseModel):
    items: list[dict] = Field(default_factory=list)
    next_cursor: str | None = None
    limit: int = 50


class TraceDetailOut(BaseModel):
    trace: dict
    spans: list[dict] = Field(default_factory=list)
    tool_calls: list[dict] = Field(default_factory=list)
    mcp_messages: list[dict] = Field(default_factory=list)
