from base64 import urlsafe_b64decode, urlsafe_b64encode
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Select, and_, case, desc, func, or_, select
from sqlalchemy.orm import Session

from agentops_api.core.config import get_settings
from agentops_api.db.models import McpMessage, Span, ToolCall, Trace


class InvalidCursorError(ValueError):
    pass


class QueryWindowTooLargeError(ValueError):
    pass


@dataclass(frozen=True)
class TraceFilters:
    limit: int = 50
    cursor: str | None = None
    started_from: datetime | None = None
    started_to: datetime | None = None
    status: list[str] | None = None
    model: str | None = None
    tool_name: str | None = None
    session_id: str | None = None


class TraceQueryService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_traces(self, project_id: str, filters: TraceFilters) -> dict:
        self._validate_query_window(filters)
        statement = self._apply_filters(
            select(Trace).where(Trace.project_id == project_id),
            filters,
        )
        statement = statement.order_by(desc(Trace.started_at), desc(Trace.id)).limit(
            filters.limit + 1
        )
        traces = list(self.db.scalars(statement).all())
        next_cursor = None
        if len(traces) > filters.limit:
            traces = traces[: filters.limit]
            next_cursor = self._encode_cursor(traces[-1])
        return {
            "items": self._serialize_trace_rows(traces),
            "next_cursor": next_cursor,
            "limit": filters.limit,
        }

    def get_trace_detail(self, project_id: str, trace_id: str) -> dict | None:
        trace = self.db.scalars(self._trace_lookup(project_id, trace_id)).first()
        if trace is None:
            return None
        spans = list(
            self.db.scalars(
                select(Span).where(Span.trace_id == trace.id).order_by(Span.started_at, Span.id)
            ).all()
        )
        span_ids = [span.id for span in spans]
        tool_calls = []
        mcp_messages = []
        if span_ids:
            tool_calls = list(
                self.db.scalars(
                    select(ToolCall).where(ToolCall.span_id.in_(span_ids)).order_by(ToolCall.created_at)
                ).all()
            )
            mcp_messages = list(
                self.db.scalars(
                    select(McpMessage)
                    .where(McpMessage.span_id.in_(span_ids))
                    .order_by(McpMessage.created_at)
                ).all()
            )
        return {
            "trace": self._serialize_trace_row(trace, spans),
            "spans": [self._serialize_span(span) for span in spans],
            "tool_calls": [self._serialize_tool_call(tool) for tool in tool_calls],
            "mcp_messages": [self._serialize_mcp_message(message) for message in mcp_messages],
        }

    def metrics_summary(self, project_id: str, filters: TraceFilters) -> dict:
        self._validate_query_window(filters)
        filtered = self._apply_filters(
            select(
                Trace.id,
                Trace.status,
                Trace.started_at,
                Trace.ended_at,
                Trace.total_cost,
                Trace.total_tokens,
            ).where(Trace.project_id == project_id),
            filters,
        ).subquery()
        duration_ms = case(
            (filtered.c.ended_at.is_(None), 0),
            else_=func.extract("epoch", filtered.c.ended_at - filtered.c.started_at) * 1000,
        )
        row = self.db.execute(
            select(
                func.count(filtered.c.id),
                func.coalesce(func.sum(case((filtered.c.status != "ok", 1), else_=0)), 0),
                func.coalesce(func.sum(filtered.c.total_cost), 0),
                func.coalesce(func.avg(duration_ms), 0),
                func.coalesce(func.sum(filtered.c.total_tokens), 0),
            )
        ).one()
        trace_count = int(row[0])
        if trace_count == 0:
            return {
                "trace_count": 0,
                "error_rate": 0,
                "total_cost": 0,
                "avg_duration_ms": 0,
                "total_tokens": 0,
            }
        return {
            "trace_count": trace_count,
            "error_rate": round(int(row[1]) / trace_count, 4),
            "total_cost": float(row[2] or Decimal("0")),
            "avg_duration_ms": int(row[3] or 0),
            "total_tokens": int(row[4] or 0),
        }

    def _apply_filters(self, statement: Select, filters: TraceFilters) -> Select:
        if filters.started_from is not None:
            statement = statement.where(Trace.started_at >= filters.started_from)
        if filters.started_to is not None:
            statement = statement.where(Trace.started_at <= filters.started_to)
        if filters.status:
            statement = statement.where(Trace.status.in_(filters.status))
        if filters.session_id:
            statement = statement.where(Trace.session_id == filters.session_id)
        if filters.model:
            model_trace_ids = select(Span.trace_id).where(
                Span.span_type == "model",
                Span.attributes["model"].astext == filters.model,
            )
            statement = statement.where(Trace.id.in_(model_trace_ids))
        if filters.tool_name:
            tool_trace_ids = (
                select(Span.trace_id)
                .join(ToolCall, ToolCall.span_id == Span.id)
                .where(ToolCall.tool_name == filters.tool_name)
            )
            statement = statement.where(Trace.id.in_(tool_trace_ids))
        if filters.cursor:
            started_at, trace_id = self._decode_cursor(filters.cursor)
            statement = statement.where(
                or_(
                    Trace.started_at < started_at,
                    and_(Trace.started_at == started_at, Trace.id < trace_id),
                )
            )
        return statement

    def _validate_query_window(self, filters: TraceFilters) -> None:
        if filters.started_from is None or filters.started_to is None:
            return
        max_days = get_settings().max_trace_query_window_days
        if max_days <= 0:
            return
        if filters.started_to < filters.started_from:
            return
        if filters.started_to - filters.started_from > timedelta(days=max_days):
            raise QueryWindowTooLargeError

    def _serialize_trace_rows(self, traces: list[Trace]) -> list[dict]:
        if not traces:
            return []
        trace_ids = [trace.id for trace in traces]
        spans = list(self.db.scalars(select(Span).where(Span.trace_id.in_(trace_ids))).all())
        spans_by_trace: dict[str, list[Span]] = {trace_id: [] for trace_id in trace_ids}
        for span in spans:
            spans_by_trace.setdefault(span.trace_id, []).append(span)

        tool_counts = dict(
            self.db.execute(
                select(Span.trace_id, func.count(ToolCall.id))
                .join(ToolCall, ToolCall.span_id == Span.id)
                .where(Span.trace_id.in_(trace_ids))
                .group_by(Span.trace_id)
            ).all()
        )
        return [
            self._serialize_trace_row(
                trace,
                spans_by_trace.get(trace.id, []),
                tool_counts.get(trace.id, 0),
            )
            for trace in traces
        ]

    def _serialize_trace_row(
        self,
        trace: Trace,
        spans: list[Span],
        tool_count: int | None = None,
    ) -> dict:
        model = next(
            (
                span.attributes.get("model")
                for span in spans
                if span.span_type == "model" and isinstance(span.attributes.get("model"), str)
            ),
            "-",
        )
        error_reason = next(
            (
                span.error.get("message")
                for span in spans
                if isinstance(span.error, dict) and isinstance(span.error.get("message"), str)
            ),
            None,
        )
        return {
            "id": trace.id,
            "external_id": trace.external_id,
            "name": trace.name,
            "status": trace.status,
            "started_at": trace.started_at.isoformat(),
            "ended_at": trace.ended_at.isoformat() if trace.ended_at else None,
            "duration_ms": self._duration_ms(trace.started_at, trace.ended_at),
            "total_tokens": trace.total_tokens or 0,
            "total_cost": float(trace.total_cost or Decimal("0")),
            "model": model,
            "tool_count": tool_count if tool_count is not None else self._tool_count(trace.id),
            "error_reason": error_reason,
            "metadata": trace.trace_metadata,
        }

    def _serialize_span(self, span: Span) -> dict:
        row = {
            "id": span.id,
            "external_id": span.external_id,
            "parent_id": span.parent_span_id,
            "span_type": span.span_type,
            "name": span.name,
            "status": span.status,
            "duration_ms": span.duration_ms or self._duration_ms(span.started_at, span.ended_at),
            "started_at": span.started_at.isoformat(),
            "input": span.input,
            "output": span.output,
            "token_usage": span.token_usage,
            "cost": float(span.cost or Decimal("0")),
            "attributes": span.attributes,
        }
        if span.error is not None:
            row["error"] = span.error
        return row

    def _serialize_tool_call(self, tool: ToolCall) -> dict:
        return {
            "span_id": tool.span_id,
            "provider": tool.provider,
            "tool_name": tool.tool_name,
            "arguments": tool.arguments,
            "result": tool.result,
            "validation_status": tool.validation_status,
        }

    def _serialize_mcp_message(self, message: McpMessage) -> dict:
        return {
            "span_id": message.span_id,
            "server_name": message.server_name,
            "method": message.method,
            "request": message.request,
            "response": message.response,
            "protocol_error": message.protocol_error,
        }

    def _trace_lookup(self, project_id: str, trace_id: str) -> Select:
        filters = [Trace.external_id == trace_id]
        if self._is_uuid(trace_id):
            filters.append(Trace.id == trace_id)
        return select(Trace).where(Trace.project_id == project_id, or_(*filters))

    def _tool_count(self, trace_id: str) -> int:
        return self.db.scalar(
            select(func.count(ToolCall.id))
            .join(Span, ToolCall.span_id == Span.id)
            .where(Span.trace_id == trace_id)
        ) or 0

    def _duration_ms(self, started_at: datetime, ended_at: datetime | None) -> int:
        if ended_at is None:
            return 0
        return max(int((ended_at - started_at).total_seconds() * 1000), 0)

    def _encode_cursor(self, trace: Trace) -> str:
        payload = f"{trace.started_at.isoformat()}|{trace.id}"
        return urlsafe_b64encode(payload.encode("utf-8")).decode("utf-8")

    def _decode_cursor(self, cursor: str) -> tuple[datetime, str]:
        try:
            payload = urlsafe_b64decode(cursor.encode("utf-8")).decode("utf-8")
            started_at, trace_id = payload.split("|", 1)
            return datetime.fromisoformat(started_at), trace_id
        except (ValueError, UnicodeDecodeError) as exc:
            raise InvalidCursorError("Invalid cursor") from exc

    def _is_uuid(self, value: str) -> bool:
        try:
            UUID(value)
        except ValueError:
            return False
        return True
