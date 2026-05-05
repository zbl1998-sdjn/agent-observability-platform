from fastapi.testclient import TestClient

from agentops_api.main import create_app


def test_trace_list_returns_demo_traces() -> None:
    client = TestClient(create_app())

    response = client.get("/v1/traces")

    assert response.status_code == 200
    body = response.json()
    assert body["items"][0]["name"] == "Refund assistant MCP run"
    assert body["items"][0]["status"] == "error"
    assert {item["model"] for item in body["items"]} == {"deepseek-v4-flash"}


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
