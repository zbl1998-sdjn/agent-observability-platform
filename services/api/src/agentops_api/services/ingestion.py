from collections import defaultdict
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from agentops_api.db.models import McpMessage, Span, ToolCall, Trace
from agentops_api.schemas.ingestion import TraceBatchAccepted, TraceBatchIn, TraceBatchOut
from agentops_api.services.privacy import redact_data


class IngestionService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def ingest_batch(self, project_id: str, batch: TraceBatchIn) -> TraceBatchOut:
        rejected: list[dict] = []
        accepted = TraceBatchAccepted(traces=0, spans=0, tool_calls=0, mcp_messages=0)

        with self.db.begin():
            trace_by_external = self._load_traces(project_id, batch)
            for trace_in in batch.traces:
                trace = trace_by_external.get(trace_in.external_id)
                if trace is None:
                    trace = Trace(project_id=project_id, external_id=trace_in.external_id)
                    self.db.add(trace)
                    trace_by_external[trace.external_id] = trace
                trace.session_id = trace_in.session_id
                trace.name = trace_in.name
                trace.status = trace_in.status
                trace.started_at = trace_in.started_at
                trace.ended_at = trace_in.ended_at
                trace.trace_metadata = redact_data(trace_in.metadata)
                accepted.traces += 1
            self.db.flush()

            valid_spans = []
            for span_in in batch.spans:
                trace = trace_by_external.get(span_in.trace_external_id)
                if trace is None:
                    rejected.append(
                        self._rejection("span", span_in.external_id, "trace_not_found")
                    )
                    continue
                valid_spans.append((span_in, trace))

            span_by_key = self._load_spans(valid_spans)
            self._delete_stale_spans_for_replayed_traces(batch, trace_by_external, span_by_key)
            valid_spans = self._filter_parent_valid_spans(valid_spans, span_by_key, rejected)
            for span_in, trace in valid_spans:
                span = span_by_key.get((trace.id, span_in.external_id))
                if span is None:
                    span = Span(trace_id=trace.id, external_id=span_in.external_id)
                    self.db.add(span)
                    span_by_key[(trace.id, span.external_id)] = span
                span.span_type = span_in.span_type
                span.name = span_in.name
                span.status = span_in.status
                span.started_at = span_in.started_at
                span.ended_at = span_in.ended_at
                span.duration_ms = span_in.duration_ms
                span.input = redact_data(span_in.input)
                span.output = redact_data(span_in.output)
                span.token_usage = span_in.token_usage
                span.cost = span_in.cost
                span.error = redact_data(span_in.error)
                span.attributes = redact_data(span_in.attributes)
                accepted.spans += 1
            self.db.flush()

            self._resolve_parent_spans(valid_spans, span_by_key)
            span_by_external = self._load_span_external_index(project_id, batch, span_by_key)
            accepted.tool_calls = self._replace_tool_calls(batch, span_by_external, rejected)
            accepted.mcp_messages = self._replace_mcp_messages(batch, span_by_external, rejected)

            touched_trace_ids = {trace.id for trace in trace_by_external.values()}
            self._recalculate_trace_summaries(touched_trace_ids)

        return TraceBatchOut(accepted=accepted, rejected=rejected)

    def _load_traces(self, project_id: str, batch: TraceBatchIn) -> dict[str, Trace]:
        external_ids = {trace.external_id for trace in batch.traces}
        external_ids.update(span.trace_external_id for span in batch.spans)
        if not external_ids:
            return {}
        traces = self.db.scalars(
            select(Trace).where(
                Trace.project_id == project_id,
                Trace.external_id.in_(external_ids),
            )
        ).all()
        return {trace.external_id: trace for trace in traces}

    def _load_spans(self, valid_spans: list[tuple]) -> dict[tuple[str, str], Span]:
        trace_ids = {trace.id for _, trace in valid_spans}
        external_ids = {span.external_id for span, _ in valid_spans}
        external_ids.update(
            span.parent_span_external_id
            for span, _ in valid_spans
            if span.parent_span_external_id is not None
        )
        if not trace_ids or not external_ids:
            return {}
        spans = self.db.scalars(
            select(Span).where(
                Span.trace_id.in_(trace_ids),
                Span.external_id.in_(external_ids),
            )
        ).all()
        return {(span.trace_id, span.external_id): span for span in spans}

    def _filter_parent_valid_spans(
        self,
        valid_spans: list[tuple],
        span_by_key: dict[tuple[str, str], Span],
        rejected: list[dict],
    ) -> list[tuple]:
        candidate_keys = set(span_by_key.keys())
        candidate_keys.update((trace.id, span.external_id) for span, trace in valid_spans)
        filtered = []
        for span_in, trace in valid_spans:
            if span_in.parent_span_external_id is None or (
                trace.id,
                span_in.parent_span_external_id,
            ) in candidate_keys:
                filtered.append((span_in, trace))
                continue
            rejected.append(self._rejection("span", span_in.external_id, "parent_span_not_found"))
        return filtered

    def _resolve_parent_spans(
        self,
        valid_spans: list[tuple],
        span_by_key: dict[tuple[str, str], Span],
    ) -> None:
        for span_in, trace in valid_spans:
            span = span_by_key[(trace.id, span_in.external_id)]
            if span_in.parent_span_external_id is None:
                span.parent_span_id = None
                continue
            parent = span_by_key[(trace.id, span_in.parent_span_external_id)]
            span.parent_span_id = parent.id
        self.db.flush()

    def _load_span_external_index(
        self,
        project_id: str,
        batch: TraceBatchIn,
        span_by_key: dict[tuple[str, str], Span],
    ) -> dict[str, Span | None]:
        requested = {tool.span_external_id for tool in batch.tool_calls}
        requested.update(message.span_external_id for message in batch.mcp_messages)
        result: dict[str, Span | None] = {}
        for span in span_by_key.values():
            if span.external_id not in requested:
                continue
            result[span.external_id] = span if span.external_id not in result else None

        missing = requested.difference(result.keys())
        if missing:
            spans = self.db.scalars(
                select(Span)
                .join(Trace, Span.trace_id == Trace.id)
                .where(
                    Trace.project_id == project_id,
                    Span.external_id.in_(missing),
                )
            ).all()
            for span in spans:
                result[span.external_id] = span if span.external_id not in result else None
        return result

    def _replace_tool_calls(
        self,
        batch: TraceBatchIn,
        span_by_external: dict[str, Span | None],
        rejected: list[dict],
    ) -> int:
        valid = []
        for tool_in in batch.tool_calls:
            span = span_by_external.get(tool_in.span_external_id)
            if span is None:
                rejected.append(
                    self._rejection("tool_call", tool_in.tool_name, "span_not_found_or_ambiguous")
                )
                continue
            valid.append((tool_in, span))
        span_ids = {span.id for _, span in valid}
        if span_ids:
            self.db.execute(delete(ToolCall).where(ToolCall.span_id.in_(span_ids)))
        for tool_in, span in valid:
            self.db.add(
                ToolCall(
                    span_id=span.id,
                    provider=tool_in.provider,
                    tool_name=tool_in.tool_name,
                    arguments=redact_data(tool_in.arguments),
                    result=redact_data(tool_in.result),
                    validation_status=tool_in.validation_status,
                )
            )
        return len(valid)

    def _replace_mcp_messages(
        self,
        batch: TraceBatchIn,
        span_by_external: dict[str, Span | None],
        rejected: list[dict],
    ) -> int:
        valid = []
        for message_in in batch.mcp_messages:
            span = span_by_external.get(message_in.span_external_id)
            if span is None:
                rejected.append(
                    self._rejection("mcp_message", message_in.method, "span_not_found_or_ambiguous")
                )
                continue
            valid.append((message_in, span))
        span_ids = {span.id for _, span in valid}
        if span_ids:
            self.db.execute(delete(McpMessage).where(McpMessage.span_id.in_(span_ids)))
        for message_in, span in valid:
            self.db.add(
                McpMessage(
                    span_id=span.id,
                    server_name=message_in.server_name,
                    method=message_in.method,
                    request=redact_data(message_in.request),
                    response=redact_data(message_in.response),
                    protocol_error=redact_data(message_in.protocol_error),
                )
            )
        return len(valid)

    def _recalculate_trace_summaries(self, trace_ids: set[str]) -> None:
        if not trace_ids:
            return
        traces = {
            trace.id: trace
            for trace in self.db.scalars(select(Trace).where(Trace.id.in_(trace_ids))).all()
        }
        spans_by_trace: dict[str, list[Span]] = defaultdict(list)
        for span in self.db.scalars(select(Span).where(Span.trace_id.in_(trace_ids))).all():
            spans_by_trace[span.trace_id].append(span)

        for trace_id, trace in traces.items():
            spans = spans_by_trace[trace_id]
            trace.total_tokens = sum(self._token_total(span.token_usage) for span in spans)
            trace.total_cost = sum((span.cost or Decimal("0") for span in spans), Decimal("0"))
            if trace.status == "ok":
                trace.status = next((span.status for span in spans if span.status != "ok"), "ok")

    def _delete_stale_spans_for_replayed_traces(
        self,
        batch: TraceBatchIn,
        trace_by_external: dict[str, Trace],
        span_by_key: dict[tuple[str, str], Span],
    ) -> None:
        replayed_trace_ids = {
            trace_by_external[trace.external_id].id
            for trace in batch.traces
            if trace.external_id in trace_by_external
        }
        if not replayed_trace_ids:
            return
        desired_by_trace = {
            trace_by_external[trace.external_id].id: {
                span.external_id
                for span in batch.spans
                if span.trace_external_id == trace.external_id
            }
            for trace in batch.traces
            if trace.external_id in trace_by_external
        }
        existing_spans = self.db.scalars(
            select(Span).where(Span.trace_id.in_(replayed_trace_ids))
        ).all()
        stale_spans = [
            span
            for span in existing_spans
            if span.external_id not in desired_by_trace[span.trace_id]
        ]
        if not stale_spans:
            return
        stale_ids = {span.id for span in stale_spans}
        if stale_ids:
            self.db.execute(delete(McpMessage).where(McpMessage.span_id.in_(stale_ids)))
            self.db.execute(delete(ToolCall).where(ToolCall.span_id.in_(stale_ids)))
            self.db.execute(delete(Span).where(Span.id.in_(stale_ids)))
        for key, span in list(span_by_key.items()):
            if span.id in stale_ids:
                del span_by_key[key]

    def _token_total(self, token_usage: dict) -> int:
        total = token_usage.get("total")
        if isinstance(total, int):
            return total
        input_tokens = token_usage.get("input", 0)
        output_tokens = token_usage.get("output", 0)
        if isinstance(input_tokens, int) and isinstance(output_tokens, int):
            return input_tokens + output_tokens
        return 0

    def _rejection(self, kind: str, external_id: str, reason: str) -> dict:
        return {"kind": kind, "external_id": external_id, "reason": reason}
