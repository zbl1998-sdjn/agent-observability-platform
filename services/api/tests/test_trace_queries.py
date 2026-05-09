from datetime import UTC, datetime, timedelta

from conftest import AUTH_HEADERS
from fastapi.testclient import TestClient

from agentops_api.db.session import SessionLocal
from agentops_api.main import create_app
from agentops_api.services.retention import RetentionService


def test_trace_list_requires_api_key() -> None:
    client = TestClient(create_app())

    response = client.get("/v1/traces")

    assert response.status_code == 401


def test_trace_list_supports_filters_and_pagination() -> None:
    client = TestClient(create_app())
    _ingest_trace(client, "trace_ok", "ok", "gpt-test", "lookup_order", 0)
    _ingest_trace(client, "trace_error", "error", "deepseek-test", "search_docs", 1)

    response = client.get("/v1/traces?status=error&model=deepseek-test", headers=AUTH_HEADERS)

    assert response.status_code == 200
    body = response.json()
    assert [item["external_id"] for item in body["items"]] == ["trace_error"]
    assert body["items"][0]["error_reason"] == "model failed"

    page_one = client.get("/v1/traces?limit=1", headers=AUTH_HEADERS).json()
    assert len(page_one["items"]) == 1
    assert page_one["next_cursor"] is not None
    page_two = client.get(
        f"/v1/traces?limit=1&cursor={page_one['next_cursor']}",
        headers=AUTH_HEADERS,
    )
    assert page_two.status_code == 200
    assert len(page_two.json()["items"]) == 1


def test_trace_list_rejects_invalid_cursor() -> None:
    client = TestClient(create_app())

    response = client.get("/v1/traces?cursor=not-a-cursor", headers=AUTH_HEADERS)

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid cursor"


def test_trace_queries_reject_overwide_time_windows() -> None:
    client = TestClient(create_app())

    response = client.get(
        "/v1/traces?from=2026-01-01T00:00:00Z&to=2026-03-10T00:00:00Z",
        headers=AUTH_HEADERS,
    )
    metrics_response = client.get(
        "/v1/metrics/summary?from=2026-01-01T00:00:00Z&to=2026-03-10T00:00:00Z",
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Trace query time range too large"
    assert metrics_response.status_code == 400
    assert metrics_response.json()["detail"] == "Trace query time range too large"


def test_trace_detail_includes_spans_tool_calls_and_mcp_messages() -> None:
    client = TestClient(create_app())
    _ingest_trace(client, "trace_detail", "ok", "gpt-test", "lookup_order", 0)

    response = client.get("/v1/traces/trace_detail", headers=AUTH_HEADERS)

    assert response.status_code == 200
    body = response.json()
    assert body["trace"]["external_id"] == "trace_detail"
    assert any(span["span_type"] == "model" for span in body["spans"])
    assert body["tool_calls"][0]["tool_name"] == "lookup_order"
    assert body["mcp_messages"][0]["method"] == "orders.read"


def test_metrics_summary_returns_database_values() -> None:
    client = TestClient(create_app())
    _ingest_trace(client, "trace_ok", "ok", "gpt-test", "lookup_order", 0)
    _ingest_trace(client, "trace_error", "error", "gpt-test", "search_docs", 1)

    response = client.get("/v1/metrics/summary", headers=AUTH_HEADERS)

    assert response.status_code == 200
    body = response.json()
    assert body["trace_count"] == 2
    assert body["error_rate"] == 0.5
    assert body["total_cost"] == 0.00028
    assert body["total_tokens"] == 28


def test_retention_purges_expired_traces() -> None:
    client = TestClient(create_app())
    _ingest_trace_at(client, "trace_expired", datetime(2026, 1, 1, 6, 30, tzinfo=UTC))
    _ingest_trace_at(client, "trace_recent", datetime(2026, 5, 1, 6, 30, tzinfo=UTC))

    with SessionLocal() as session:
        purged = RetentionService(session).purge_expired_traces(
            now=datetime(2026, 5, 6, 6, 30, tzinfo=UTC)
        )
        session.commit()

    assert purged == 1
    body = client.get("/v1/traces", headers=AUTH_HEADERS).json()
    assert [item["external_id"] for item in body["items"]] == ["trace_recent"]


def _ingest_trace(
    client: TestClient,
    external_id: str,
    status: str,
    model: str,
    tool_name: str,
    minute_offset: int,
) -> None:
    started_at = datetime(2026, 5, 5, 6, 30, tzinfo=UTC) + timedelta(minutes=minute_offset)
    ended_at = started_at + timedelta(milliseconds=120)
    error = {"type": "ModelError", "message": "model failed"} if status != "ok" else None
    payload = {
        "traces": [
            {
                "external_id": external_id,
                "session_id": "session_001",
                "name": f"{external_id} run",
                "status": status,
                "started_at": started_at.isoformat(),
                "ended_at": ended_at.isoformat(),
            }
        ],
        "spans": [
            {
                "external_id": f"{external_id}_span_model",
                "trace_external_id": external_id,
                "span_type": "model",
                "name": "model call",
                "status": status,
                "started_at": started_at.isoformat(),
                "ended_at": ended_at.isoformat(),
                "duration_ms": 120,
                "token_usage": {"input": 10, "output": 4, "total": 14},
                "cost": "0.000140",
                "error": error,
                "attributes": {"model": model},
            }
        ],
        "tool_calls": [
            {
                "span_external_id": f"{external_id}_span_model",
                "provider": "openai",
                "tool_name": tool_name,
                "arguments": {"order_id": "A-10045"},
                "result": {"status": "delivered"},
                "validation_status": "valid",
            }
        ],
        "mcp_messages": [
            {
                "span_external_id": f"{external_id}_span_model",
                "server_name": "orders",
                "method": "orders.read",
                "request": {"order_id": "A-10045"},
                "response": {"status": "delivered"},
            }
        ],
    }

    response = client.post("/v1/traces/batch", json=payload, headers=AUTH_HEADERS)
    assert response.status_code == 202


def _ingest_trace_at(client: TestClient, external_id: str, started_at: datetime) -> None:
    response = client.post(
        "/v1/traces/batch",
        json={
            "traces": [
                {
                    "external_id": external_id,
                    "name": f"{external_id} run",
                    "status": "ok",
                    "started_at": started_at.isoformat(),
                    "ended_at": (started_at + timedelta(milliseconds=120)).isoformat(),
                }
            ]
        },
        headers=AUTH_HEADERS,
    )
    assert response.status_code == 202
