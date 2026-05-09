from __future__ import annotations

from collections.abc import Callable
from uuid import uuid4

from agentops_sdk.serialization import to_jsonable
from agentops_sdk.tracing import TraceRecorder


class McpClientMiddleware:
    def __init__(
        self,
        sender: Callable[[str, dict], object],
        recorder: TraceRecorder,
        trace_external_id: str,
        *,
        server_name: str,
    ) -> None:
        self._sender = sender
        self._recorder = recorder
        self._trace_external_id = trace_external_id
        self._server_name = server_name

    def request(self, method: str, params: dict | None = None) -> object:
        request = {"method": method, "params": params or {}}
        return _record_mcp_call(
            recorder=self._recorder,
            trace_external_id=self._trace_external_id,
            server_name=self._server_name,
            method=method,
            request=request,
            call=lambda: self._sender(method, params or {}),
            side="client",
        )


class McpServerMiddleware:
    def __init__(
        self,
        handler: Callable[[str, dict], object],
        recorder: TraceRecorder,
        trace_external_id: str,
        *,
        server_name: str,
    ) -> None:
        self._handler = handler
        self._recorder = recorder
        self._trace_external_id = trace_external_id
        self._server_name = server_name

    def handle(self, method: str, params: dict | None = None) -> object:
        request = {"method": method, "params": params or {}}
        return _record_mcp_call(
            recorder=self._recorder,
            trace_external_id=self._trace_external_id,
            server_name=self._server_name,
            method=method,
            request=request,
            call=lambda: self._handler(method, params or {}),
            side="server",
        )


def _record_mcp_call(
    recorder: TraceRecorder,
    trace_external_id: str,
    server_name: str,
    method: str,
    request: dict,
    call: Callable[[], object],
    side: str,
) -> object:
    span_external_id = f"span_mcp_{uuid4().hex}"
    with recorder.start_span(
        trace_external_id=trace_external_id,
        name=f"mcp.{side}:{server_name}.{method}",
        external_id=span_external_id,
        span_type="mcp",
        input_payload=request,
        attributes={"server": server_name, "method": method, "side": side},
    ) as span:
        try:
            response = call()
        except Exception as exc:
            protocol_error = {"type": exc.__class__.__name__, "message": str(exc)}
            recorder._record_mcp_message(
                span_external_id=span_external_id,
                server_name=server_name,
                method=method,
                request=request,
                response={},
                protocol_error=protocol_error,
            )
            raise
        output = to_jsonable(response)
        response_payload = output if isinstance(output, dict) else {"response": output}
        protocol_error = _protocol_error(response_payload)
        if protocol_error is not None:
            span.status = "error"
            span.error = {"type": "McpProtocolError", "message": str(protocol_error)}
        span.set_output(response_payload)
        recorder._record_mcp_message(
            span_external_id=span_external_id,
            server_name=server_name,
            method=method,
            request=request,
            response=response_payload,
            protocol_error=protocol_error,
        )
        return response


def _protocol_error(response: dict) -> dict | None:
    error = response.get("error")
    return error if isinstance(error, dict) else None
