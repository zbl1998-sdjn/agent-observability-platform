from datetime import UTC, datetime

from fastapi.testclient import TestClient

from agentops_api.main import create_app


def test_trace_batch_requires_api_key() -> None:
    client = TestClient(create_app())

    response = client.post("/v1/traces/batch", json={"traces": []})

    assert response.status_code == 401


def test_trace_batch_accepts_valid_payload() -> None:
    client = TestClient(create_app())
    now = datetime(2026, 5, 5, 6, 30, tzinfo=UTC).isoformat()

    payload = {
        "traces": [
            {
                "external_id": "trace_001",
                "session_id": "session_001",
                "name": "weather agent run",
                "status": "ok",
                "started_at": now,
                "ended_at": now,
                "metadata": {"env": "test"},
            }
        ],
        "spans": [
            {
                "external_id": "span_model_001",
                "trace_external_id": "trace_001",
                "parent_span_external_id": None,
                "span_type": "model",
                "name": "gpt model call",
                "status": "ok",
                "started_at": now,
                "ended_at": now,
                "duration_ms": 120,
                "input": {"messages": ["hi"]},
                "output": {"content": "hello"},
                "token_usage": {"input": 10, "output": 4, "total": 14},
                "cost": "0.000140",
                "attributes": {"model": "gpt-test"},
            }
        ],
        "tool_calls": [],
        "mcp_messages": [],
    }

    response = client.post(
        "/v1/traces/batch",
        json=payload,
        headers={"X-API-Key": "dev_project_key", "Idempotency-Key": "batch-001"},
    )

    assert response.status_code == 202
    assert response.json()["accepted"] == {
        "traces": 1,
        "spans": 1,
        "tool_calls": 0,
        "mcp_messages": 0,
    }
    assert response.json()["rejected"] == []
