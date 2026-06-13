from datetime import UTC, datetime

from conftest import AUTH_HEADERS
from fastapi.testclient import TestClient
from sqlalchemy import select

from agentops_api.db.models import AuditLog
from agentops_api.db.session import SessionLocal
from agentops_api.main import create_app

REDACTION_API_KEY_FIXTURE = "ak_live_" + "dummy_redaction_key"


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

    response = client.post("/v1/traces/batch", json=payload, headers=AUTH_HEADERS)

    assert response.status_code == 202
    assert response.json()["accepted"] == {
        "traces": 1,
        "spans": 1,
        "tool_calls": 0,
        "mcp_messages": 0,
    }
    assert response.json()["rejected"] == []

    list_response = client.get("/v1/traces", headers=AUTH_HEADERS)
    assert list_response.status_code == 200
    assert list_response.json()["items"][0]["external_id"] == "trace_001"
    assert list_response.json()["items"][0]["model"] == "gpt-test"
    assert list_response.json()["items"][0]["total_tokens"] == 14


def test_trace_batch_is_idempotent_by_external_ids() -> None:
    client = TestClient(create_app())
    now = datetime(2026, 5, 5, 6, 30, tzinfo=UTC).isoformat()
    payload = {
        "traces": [
            {
                "external_id": "trace_idempotent",
                "name": "idempotent run",
                "status": "ok",
                "started_at": now,
                "ended_at": now,
            }
        ],
        "spans": [
            {
                "external_id": "span_idempotent",
                "trace_external_id": "trace_idempotent",
                "span_type": "model",
                "name": "model call",
                "status": "ok",
                "started_at": now,
                "ended_at": now,
                "token_usage": {"total": 3},
                "attributes": {"model": "gpt-test"},
            }
        ],
        "tool_calls": [
            {
                "span_external_id": "span_idempotent",
                "provider": "openai",
                "tool_name": "lookup_order",
            }
        ],
        "mcp_messages": [],
    }

    first_response = client.post("/v1/traces/batch", json=payload, headers=AUTH_HEADERS)
    second_response = client.post("/v1/traces/batch", json=payload, headers=AUTH_HEADERS)

    assert first_response.status_code == 202
    assert second_response.status_code == 202
    detail = client.get("/v1/traces/trace_idempotent", headers=AUTH_HEADERS).json()
    assert len(detail["spans"]) == 1
    assert len(detail["tool_calls"]) == 1


def test_trace_batch_idempotency_key_replays_response_and_rejects_mismatch() -> None:
    client = TestClient(create_app())
    now = datetime(2026, 5, 5, 6, 30, tzinfo=UTC).isoformat()
    payload = {
        "traces": [
            {
                "external_id": "trace_idempotency_key",
                "name": "idempotency key run",
                "status": "ok",
                "started_at": now,
            }
        ]
    }
    headers = {**AUTH_HEADERS, "Idempotency-Key": "batch-001"}

    first_response = client.post("/v1/traces/batch", json=payload, headers=headers)
    second_response = client.post("/v1/traces/batch", json=payload, headers=headers)
    mismatch_response = client.post(
        "/v1/traces/batch",
        json={
            "traces": [
                {
                    "external_id": "trace_idempotency_key_other",
                    "name": "different payload",
                    "status": "ok",
                    "started_at": now,
                }
            ]
        },
        headers=headers,
    )

    assert first_response.status_code == 202
    assert second_response.status_code == 202
    assert second_response.json() == first_response.json()
    assert mismatch_response.status_code == 409


def test_trace_replay_removes_omitted_old_spans() -> None:
    client = TestClient(create_app())
    now = datetime(2026, 5, 5, 6, 30, tzinfo=UTC).isoformat()
    first_payload = {
        "traces": [
            {
                "external_id": "trace_replay_replace",
                "name": "replace run",
                "status": "ok",
                "started_at": now,
            }
        ],
        "spans": [
            {
                "external_id": "old_error_span",
                "trace_external_id": "trace_replay_replace",
                "span_type": "model",
                "name": "old error",
                "status": "error",
                "started_at": now,
                "token_usage": {"total": 100},
            }
        ],
    }
    second_payload = {
        "traces": [
            {
                "external_id": "trace_replay_replace",
                "name": "replace run",
                "status": "ok",
                "started_at": now,
            }
        ],
        "spans": [
            {
                "external_id": "new_ok_span",
                "trace_external_id": "trace_replay_replace",
                "span_type": "model",
                "name": "new ok",
                "status": "ok",
                "started_at": now,
                "token_usage": {"total": 1},
            }
        ],
    }

    first_response = client.post("/v1/traces/batch", json=first_payload, headers=AUTH_HEADERS)
    second_response = client.post("/v1/traces/batch", json=second_payload, headers=AUTH_HEADERS)

    assert first_response.status_code == 202
    assert second_response.status_code == 202
    detail = client.get("/v1/traces/trace_replay_replace", headers=AUTH_HEADERS).json()

    assert [span["external_id"] for span in detail["spans"]] == ["new_ok_span"]
    assert detail["trace"]["status"] == "ok"
    assert detail["trace"]["total_tokens"] == 1


def test_trace_batch_rejects_unknown_references() -> None:
    client = TestClient(create_app())
    now = datetime(2026, 5, 5, 6, 30, tzinfo=UTC).isoformat()

    response = client.post(
        "/v1/traces/batch",
        json={
            "traces": [],
            "spans": [
                {
                    "external_id": "orphan_span",
                    "trace_external_id": "missing_trace",
                    "span_type": "model",
                    "name": "orphan",
                    "started_at": now,
                }
            ],
            "tool_calls": [],
            "mcp_messages": [],
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 202
    assert response.json()["accepted"]["spans"] == 0
    assert response.json()["rejected"] == [
        {"kind": "span", "external_id": "orphan_span", "reason": "trace_not_found"}
    ]


def test_trace_batch_redacts_sensitive_payload_data() -> None:
    client = TestClient(create_app())
    now = datetime(2026, 5, 5, 6, 30, tzinfo=UTC).isoformat()

    response = client.post(
        "/v1/traces/batch",
        json={
            "traces": [
                {
                    "external_id": "trace_redaction",
                    "name": "redaction run",
                    "started_at": now,
                    "metadata": {"email": "alice@example.com"},
                }
            ],
            "spans": [
                {
                    "external_id": "span_redaction",
                    "trace_external_id": "trace_redaction",
                    "span_type": "model",
                    "name": "model call",
                    "started_at": now,
                    "input": {
                        "messages": [
                            {"content": f"email alice@example.com key {REDACTION_API_KEY_FIXTURE}"}
                        ],
                        "password": "super-secret",
                    },
                    "output": {"authorization": "Bearer token-123"},
                    "attributes": {"api_key": REDACTION_API_KEY_FIXTURE},
                }
            ],
            "tool_calls": [
                {
                    "span_external_id": "span_redaction",
                    "provider": "openai",
                    "tool_name": "lookup",
                    "arguments": {"token": "abc"},
                    "result": {"owner": "bob@example.com"},
                }
            ],
            "mcp_messages": [
                {
                    "span_external_id": "span_redaction",
                    "server_name": "orders",
                    "method": "tools/call",
                    "request": {"secret": "hidden"},
                    "response": {"contact": "carol@example.com"},
                }
            ],
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 202
    detail = client.get("/v1/traces/trace_redaction", headers=AUTH_HEADERS).json()
    span = detail["spans"][0]
    assert span["input"]["password"] == "[REDACTED]"
    assert span["input"]["messages"][0]["content"] == "email [REDACTED] key [REDACTED]"
    assert span["output"]["authorization"] == "[REDACTED]"
    assert span["attributes"]["api_key"] == "[REDACTED]"
    assert detail["tool_calls"][0]["arguments"]["token"] == "[REDACTED]"
    assert detail["tool_calls"][0]["result"]["owner"] == "[REDACTED]"
    assert detail["mcp_messages"][0]["request"]["secret"] == "[REDACTED]"
    assert detail["mcp_messages"][0]["response"]["contact"] == "[REDACTED]"


def test_trace_read_writes_audit_log() -> None:
    client = TestClient(create_app())
    now = datetime(2026, 5, 5, 6, 30, tzinfo=UTC).isoformat()
    client.post(
        "/v1/traces/batch",
        json={
            "traces": [
                {
                    "external_id": "trace_audit",
                    "name": "audit run",
                    "started_at": now,
                }
            ]
        },
        headers=AUTH_HEADERS,
    )

    response = client.get("/v1/traces/trace_audit", headers=AUTH_HEADERS)

    assert response.status_code == 200
    with SessionLocal() as session:
        action = session.scalars(
            select(AuditLog.action).where(
                AuditLog.action == "trace.read",
                AuditLog.resource_id == "trace_audit",
            )
        ).first()
    assert action == "trace.read"


def test_request_body_size_limit_rejects_oversized_payload() -> None:
    client = TestClient(create_app())

    response = client.post(
        "/v1/traces/batch",
        json={"traces": [], "oversized": "x" * 2_200_000},
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 413
