from __future__ import annotations

import atexit
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import RLock

from agentops_sdk.client import AgentOpsClient
from agentops_sdk.dispatcher import Batch, BatchDispatcher


def utc_now() -> datetime:
    return datetime.now(UTC)


def to_iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


@dataclass
class SpanContext:
    recorder: TraceRecorder
    trace_external_id: str
    name: str
    external_id: str
    span_type: str
    parent_span_external_id: str | None = None
    status: str = "ok"
    input: dict = field(default_factory=dict)
    output: dict = field(default_factory=dict)
    attributes: dict = field(default_factory=dict)
    error: dict | None = None
    token_usage: dict = field(default_factory=dict)
    cost: str = "0"
    started_at: datetime = field(default_factory=utc_now)
    ended_at: datetime | None = None

    def __enter__(self) -> SpanContext:
        self.started_at = utc_now()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.ended_at = utc_now()
        if exc is not None:
            self.status = "error"
            self.error = {"type": exc_type.__name__ if exc_type else "Error", "message": str(exc)}
        self.recorder._record_span(self)

    def set_token_usage(self, input_tokens: int, output_tokens: int) -> None:
        self.token_usage = {
            "input": input_tokens,
            "output": output_tokens,
            "total": input_tokens + output_tokens,
        }

    def set_output(self, output: dict) -> None:
        self.output = output

    def set_input(self, input_payload: dict) -> None:
        self.input = input_payload


@dataclass
class TraceContext:
    recorder: TraceRecorder
    name: str
    external_id: str
    session_id: str | None = None
    metadata: dict = field(default_factory=dict)
    status: str = "ok"
    started_at: datetime = field(default_factory=utc_now)
    ended_at: datetime | None = None

    def __enter__(self) -> TraceContext:
        self.started_at = utc_now()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.ended_at = utc_now()
        if exc is not None:
            self.status = "error"
        self.recorder._record_trace(self)

    def start_model_span(self, name: str, external_id: str) -> SpanContext:
        return SpanContext(
            recorder=self.recorder,
            trace_external_id=self.external_id,
            name=name,
            external_id=external_id,
            span_type="model",
        )

    def start_tool_span(self, name: str, external_id: str) -> SpanContext:
        return SpanContext(
            recorder=self.recorder,
            trace_external_id=self.external_id,
            name=name,
            external_id=external_id,
            span_type="tool",
        )

    def record_mcp_message(
        self,
        span_external_id: str,
        server_name: str,
        method: str,
        request: dict,
        response: dict,
        protocol_error: dict | None = None,
    ) -> None:
        self.recorder._record_mcp_message(
            span_external_id=span_external_id,
            server_name=server_name,
            method=method,
            request=request,
            response=response,
            protocol_error=protocol_error,
        )


class TraceRecorder:
    def __init__(
        self,
        client: AgentOpsClient | None = None,
        *,
        auto_flush: bool = True,
        flush_interval_seconds: float = 5.0,
        max_batch_items: int = 100,
        max_retries: int = 3,
        retry_backoff_seconds: float = 0.25,
    ) -> None:
        self._client = client
        self._lock = RLock()
        self._traces: list[dict] = []
        self._spans: list[dict] = []
        self._tool_calls: list[dict] = []
        self._mcp_messages: list[dict] = []
        self._max_batch_items = max_batch_items
        self._dispatcher: BatchDispatcher | None = None
        self._closed = False
        if client is not None and auto_flush:
            self._dispatcher = BatchDispatcher(
                drain_batch=self._drain_batch,
                send_batch=self._send_batch,
                requeue_batch=self._requeue_batch,
                has_data=self._has_data,
                flush_interval_seconds=flush_interval_seconds,
                max_retries=max_retries,
                retry_backoff_seconds=retry_backoff_seconds,
            )
            self._dispatcher.start()
            atexit.register(self.close)

    def start_trace(
        self,
        name: str,
        external_id: str,
        session_id: str | None = None,
        metadata: dict | None = None,
    ) -> TraceContext:
        return TraceContext(
            recorder=self,
            name=name,
            external_id=external_id,
            session_id=session_id,
            metadata=metadata or {},
        )

    def start_span(
        self,
        trace_external_id: str,
        name: str,
        external_id: str,
        span_type: str,
        parent_span_external_id: str | None = None,
        input_payload: dict | None = None,
        attributes: dict | None = None,
    ) -> SpanContext:
        return SpanContext(
            recorder=self,
            trace_external_id=trace_external_id,
            name=name,
            external_id=external_id,
            span_type=span_type,
            parent_span_external_id=parent_span_external_id,
            input=input_payload or {},
            attributes=attributes or {},
        )

    def record_tool_call(
        self,
        span_external_id: str,
        provider: str,
        tool_name: str,
        arguments: dict,
        result: dict,
        validation_status: str = "not_checked",
    ) -> None:
        with self._lock:
            self._tool_calls.append(
                {
                    "span_external_id": span_external_id,
                    "provider": provider,
                    "tool_name": tool_name,
                    "arguments": arguments,
                    "result": result,
                    "validation_status": validation_status,
                }
            )
        self._notify_if_ready()

    def _record_mcp_message(
        self,
        span_external_id: str,
        server_name: str,
        method: str,
        request: dict,
        response: dict,
        protocol_error: dict | None,
    ) -> None:
        with self._lock:
            self._mcp_messages.append(
                {
                    "span_external_id": span_external_id,
                    "server_name": server_name,
                    "method": method,
                    "request": request,
                    "response": response,
                    "protocol_error": protocol_error,
                }
            )
        self._notify_if_ready()

    def _record_trace(self, trace: TraceContext) -> None:
        with self._lock:
            self._traces.append(
                {
                    "external_id": trace.external_id,
                    "session_id": trace.session_id,
                    "name": trace.name,
                    "status": trace.status,
                    "started_at": to_iso(trace.started_at),
                    "ended_at": to_iso(trace.ended_at),
                    "metadata": trace.metadata,
                }
            )
        self._notify_if_ready()

    def _record_span(self, span: SpanContext) -> None:
        duration_ms = None
        if span.ended_at is not None:
            duration_ms = int((span.ended_at - span.started_at).total_seconds() * 1000)
        with self._lock:
            self._spans.append(
                {
                    "external_id": span.external_id,
                    "trace_external_id": span.trace_external_id,
                    "parent_span_external_id": span.parent_span_external_id,
                    "span_type": span.span_type,
                    "name": span.name,
                    "status": span.status,
                    "started_at": to_iso(span.started_at),
                    "ended_at": to_iso(span.ended_at),
                    "duration_ms": duration_ms,
                    "input": span.input,
                    "output": span.output,
                    "token_usage": span.token_usage,
                    "cost": span.cost,
                    "error": span.error,
                    "attributes": span.attributes,
                }
            )
        self._notify_if_ready()

    def to_batch(self) -> Batch:
        with self._lock:
            return {
                "traces": list(self._traces),
                "spans": list(self._spans),
                "tool_calls": list(self._tool_calls),
                "mcp_messages": list(self._mcp_messages),
            }

    def flush(self) -> Batch:
        payload = self._drain_batch()
        if self._client is not None and any(payload.values()):
            self._send_batch(payload)
        return payload

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._dispatcher is not None:
            self._dispatcher.close()
            with suppress(ValueError):
                atexit.unregister(self.close)
            return
        if self._client is not None:
            self.flush()

    def _drain_batch(self) -> Batch:
        with self._lock:
            payload = self.to_batch()
            self._traces = []
            self._spans = []
            self._tool_calls = []
            self._mcp_messages = []
            return payload

    def _requeue_batch(self, payload: Batch) -> None:
        with self._lock:
            self._traces = payload["traces"] + self._traces
            self._spans = payload["spans"] + self._spans
            self._tool_calls = payload["tool_calls"] + self._tool_calls
            self._mcp_messages = payload["mcp_messages"] + self._mcp_messages

    def _send_batch(self, payload: Batch) -> None:
        if self._client is None:
            return
        self._client.ingest_batch(payload)

    def _has_data(self) -> bool:
        return self._item_count() > 0

    def _notify_if_ready(self) -> None:
        if self._dispatcher is not None and self._item_count() >= self._max_batch_items:
            self._dispatcher.notify()

    def _item_count(self) -> int:
        with self._lock:
            return (
                len(self._traces)
                + len(self._spans)
                + len(self._tool_calls)
                + len(self._mcp_messages)
            )
