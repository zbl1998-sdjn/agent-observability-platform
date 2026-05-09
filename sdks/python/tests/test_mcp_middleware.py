import pytest

from agentops_sdk import McpClientMiddleware, McpServerMiddleware, TraceRecorder


def test_mcp_client_middleware_records_request_response_and_method() -> None:
    recorder = TraceRecorder()
    middleware = McpClientMiddleware(
        sender=lambda method, params: {"result": {"method": method, "params": params}},
        recorder=recorder,
        trace_external_id="trace_mcp_001",
        server_name="orders",
    )

    with recorder.start_trace(name="mcp", external_id="trace_mcp_001"):
        response = middleware.request("orders.read", {"order_id": "A-10045"})

    payload = recorder.to_batch()

    assert response == {"result": {"method": "orders.read", "params": {"order_id": "A-10045"}}}
    assert payload["spans"][0]["span_type"] == "mcp"
    assert payload["spans"][0]["attributes"] == {
        "server": "orders",
        "method": "orders.read",
        "side": "client",
    }
    assert payload["mcp_messages"][0]["server_name"] == "orders"
    assert payload["mcp_messages"][0]["method"] == "orders.read"
    assert payload["mcp_messages"][0]["request"]["params"] == {"order_id": "A-10045"}
    assert payload["mcp_messages"][0]["protocol_error"] is None


def test_mcp_server_middleware_records_protocol_error_response() -> None:
    recorder = TraceRecorder()
    middleware = McpServerMiddleware(
        handler=lambda method, params: {"error": {"code": -32601, "message": method}},
        recorder=recorder,
        trace_external_id="trace_mcp_error",
        server_name="orders",
    )

    with recorder.start_trace(name="mcp", external_id="trace_mcp_error"):
        response = middleware.handle("orders.missing", {})

    payload = recorder.to_batch()

    assert response == {"error": {"code": -32601, "message": "orders.missing"}}
    assert payload["spans"][0]["status"] == "error"
    assert payload["mcp_messages"][0]["protocol_error"] == {
        "code": -32601,
        "message": "orders.missing",
    }


def test_mcp_client_middleware_records_transport_exception() -> None:
    recorder = TraceRecorder()
    middleware = McpClientMiddleware(
        sender=lambda method, params: (_ for _ in ()).throw(RuntimeError("transport failed")),
        recorder=recorder,
        trace_external_id="trace_mcp_exception",
        server_name="orders",
    )

    with recorder.start_trace(name="mcp", external_id="trace_mcp_exception"):
        with pytest.raises(RuntimeError, match="transport failed"):
            middleware.request("orders.read", {})

    payload = recorder.to_batch()

    assert payload["spans"][0]["status"] == "error"
    assert payload["mcp_messages"][0]["protocol_error"] == {
        "type": "RuntimeError",
        "message": "transport failed",
    }
