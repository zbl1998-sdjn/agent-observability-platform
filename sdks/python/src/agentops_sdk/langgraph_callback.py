from __future__ import annotations

from uuid import uuid4

from agentops_sdk.serialization import to_jsonable
from agentops_sdk.tracing import SpanContext, TraceRecorder


class LangGraphCallbackHandler:
    def __init__(self, recorder: TraceRecorder, trace_external_id: str) -> None:
        self._recorder = recorder
        self._trace_external_id = trace_external_id
        self._active: dict[tuple[str, str], SpanContext] = {}

    def on_node_start(
        self,
        node: str,
        state: dict | None = None,
        *,
        run_id: str | None = None,
    ) -> str:
        span = self._start_active_span(
            kind="node",
            key=run_id or node,
            name=f"langgraph.node:{node}",
            span_type="langgraph",
            input_payload={"state": to_jsonable(state or {})},
            attributes={"node": node},
        )
        return span.external_id

    def on_node_end(
        self,
        node: str,
        state: dict | None = None,
        *,
        run_id: str | None = None,
    ) -> None:
        span = self._pop_active_span("node", run_id or node)
        span.set_output({"state": to_jsonable(state or {})})
        span.__exit__(None, None, None)

    def on_node_error(
        self,
        node: str,
        error: Exception,
        state: dict | None = None,
        *,
        run_id: str | None = None,
    ) -> None:
        span = self._pop_active_span("node", run_id or node)
        span.set_output({"state": to_jsonable(state or {})})
        span.__exit__(type(error), error, error.__traceback__)

    def on_edge(self, source: str, target: str, state: dict | None = None) -> str:
        span_external_id = f"span_langgraph_edge_{uuid4().hex}"
        with self._recorder.start_span(
            trace_external_id=self._trace_external_id,
            name=f"langgraph.edge:{source}->{target}",
            external_id=span_external_id,
            span_type="langgraph",
            input_payload={"state": to_jsonable(state or {})},
            attributes={"source": source, "target": target, "edge": f"{source}->{target}"},
        ):
            pass
        return span_external_id

    def on_tool_start(
        self,
        tool_name: str,
        arguments: dict | None = None,
        *,
        run_id: str | None = None,
        node: str | None = None,
    ) -> str:
        span = self._start_active_span(
            kind="tool",
            key=run_id or tool_name,
            name=f"langgraph.tool:{tool_name}",
            span_type="tool",
            input_payload={"arguments": to_jsonable(arguments or {})},
            attributes={"tool_name": tool_name, "node": node},
        )
        return span.external_id

    def on_tool_end(
        self,
        tool_name: str,
        result: dict | None = None,
        *,
        run_id: str | None = None,
        arguments: dict | None = None,
    ) -> None:
        span = self._pop_active_span("tool", run_id or tool_name)
        span.set_output({"result": to_jsonable(result or {})})
        span.__exit__(None, None, None)
        self._recorder.record_tool_call(
            span_external_id=span.external_id,
            provider="langgraph",
            tool_name=tool_name,
            arguments=arguments or span.input.get("arguments", {}),
            result=result or {},
            validation_status="not_checked",
        )

    def on_tool_error(
        self,
        tool_name: str,
        error: Exception,
        *,
        run_id: str | None = None,
    ) -> None:
        span = self._pop_active_span("tool", run_id or tool_name)
        span.__exit__(type(error), error, error.__traceback__)
        self._recorder.record_tool_call(
            span_external_id=span.external_id,
            provider="langgraph",
            tool_name=tool_name,
            arguments=span.input.get("arguments", {}),
            result={},
            validation_status="error",
        )

    def _start_active_span(
        self,
        kind: str,
        key: str,
        name: str,
        span_type: str,
        input_payload: dict,
        attributes: dict,
    ) -> SpanContext:
        span = self._recorder.start_span(
            trace_external_id=self._trace_external_id,
            name=name,
            external_id=f"span_langgraph_{kind}_{uuid4().hex}",
            span_type=span_type,
            input_payload=input_payload,
            attributes=attributes,
        )
        span.__enter__()
        self._active[(kind, key)] = span
        return span

    def _pop_active_span(self, kind: str, key: str) -> SpanContext:
        active_key = (kind, key)
        if active_key not in self._active:
            raise ValueError(f"No active LangGraph {kind} span for {key}")
        return self._active.pop(active_key)
