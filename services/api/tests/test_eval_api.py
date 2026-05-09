import json
import socket

import httpx
from conftest import AUTH_HEADERS, DEV_API_KEY_ID
from fastapi.testclient import TestClient
from sqlalchemy import select

from agentops_api.core.config import get_settings
from agentops_api.core.security import hash_api_key
from agentops_api.db.models import ApiKey, EvalJob, EvalResult
from agentops_api.db.session import SessionLocal
from agentops_api.main import create_app
from agentops_api.services.eval_queue import EvalQueueService


def test_eval_dataset_crud_case_and_export_flow() -> None:
    client = TestClient(create_app())

    create_response = client.post(
        "/v1/eval-datasets",
        json={"name": "Regression", "version": "v1", "metadata": {"owner": "qa"}},
        headers=AUTH_HEADERS,
    )

    assert create_response.status_code == 201
    dataset = create_response.json()
    dataset_id = dataset["id"]
    assert dataset["name"] == "Regression"
    assert dataset["case_count"] == 0

    case_response = client.post(
        f"/v1/eval-datasets/{dataset_id}/cases",
        json={
            "name": "Refund case",
            "input": {"question": "refund?"},
            "expected_tools": ["lookup_order"],
            "expected_arguments": {"lookup_order": {"order_id": "A-10045"}},
            "assertions": [{"kind": "status", "value": "ok"}],
        },
        headers=AUTH_HEADERS,
    )

    assert case_response.status_code == 201
    case = case_response.json()
    assert case["expected_tools"] == ["lookup_order"]

    patch_response = client.patch(
        f"/v1/eval-datasets/cases/{case['id']}",
        json={"name": "Refund case updated"},
        headers=AUTH_HEADERS,
    )

    assert patch_response.status_code == 200
    assert patch_response.json()["name"] == "Refund case updated"

    detail_response = client.get(f"/v1/eval-datasets/{dataset_id}", headers=AUTH_HEADERS)
    assert detail_response.status_code == 200
    assert detail_response.json()["case_count"] == 1
    assert detail_response.json()["cases"][0]["name"] == "Refund case updated"

    export_response = client.get(f"/v1/eval-datasets/{dataset_id}/export", headers=AUTH_HEADERS)
    assert export_response.status_code == 200
    assert export_response.json()["dataset"] == {
        "name": "Regression",
        "version": "v1",
        "metadata": {"owner": "qa"},
    }

    delete_response = client.delete(f"/v1/eval-datasets/{dataset_id}", headers=AUTH_HEADERS)
    assert delete_response.status_code == 204


def test_eval_dataset_import_lists_cases() -> None:
    client = TestClient(create_app())

    import_response = client.post(
        "/v1/eval-datasets/import",
        json={
            "dataset": {"name": "Imported", "version": "v1", "metadata": {}},
            "cases": [{"name": "Case 1", "input": {"prompt": "hi"}}],
        },
        headers=AUTH_HEADERS,
    )

    assert import_response.status_code == 201
    assert import_response.json()["case_count"] == 1

    list_response = client.get("/v1/eval-datasets", headers=AUTH_HEADERS)
    assert list_response.status_code == 200
    assert list_response.json()["items"][0]["name"] == "Imported"


def test_eval_datasets_require_api_key() -> None:
    client = TestClient(create_app())

    response = client.get("/v1/eval-datasets")

    assert response.status_code == 401


def test_eval_run_replays_dataset_against_http_target(monkeypatch) -> None:
    client = TestClient(create_app())
    dataset_id = _create_dataset_with_case(client)
    calls = []

    def fake_send(request, follow_redirects=False):
        calls.append(
            {
                "url": str(request.url),
                "json": json.loads(request.content),
                "headers": dict(request.headers),
            }
        )
        assert follow_redirects is False
        return httpx.Response(
            200,
            request=request,
            json={
                "answer": "ok",
                "trace_id": "trace_external_from_agent",
                "tool_calls": [{"tool_name": "lookup_order", "arguments": {}}],
            },
        )

    _patch_external_send(monkeypatch, fake_send)

    response = client.post(
        "/v1/eval-runs",
        json={
            "dataset_id": dataset_id,
            "target": {
                "kind": "http",
                "url": "http://agent.test/run",
                "headers": {"X-Agent-Version": "test"},
                "timeout_seconds": 5,
            },
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "queued"
    assert body["score_summary"]["case_count"] == 1
    assert body["results"] == []
    assert calls == []

    assert _drain_eval_queue() == 1
    assert calls[0]["url"] == "http://agent.test/run"
    assert calls[0]["json"]["input"] == {"question": "refund?"}
    assert calls[0]["headers"]["x-agent-version"] == "test"

    read_response = client.get(f"/v1/eval-runs/{body['id']}", headers=AUTH_HEADERS)
    assert read_response.status_code == 200
    read_body = read_response.json()
    assert read_body["status"] == "completed"
    assert read_body["pass_rate"] == 1.0
    assert read_body["results"][0]["passed"] is True
    assert read_body["results"][0]["output"]["trace_id"] == "trace_external_from_agent"
    assert read_body["results"][0]["output"]["tool_calls"] == [
        {"tool_name": "lookup_order", "status": None}
    ]
    assert read_body["results"][0]["output"]["artifact"]["stored"] is False
    assert read_body["results"][0]["trace_id"] == "trace_external_from_agent"
    assert read_body["results"][0]["scores"]["tool_selection"] == 1.0


def test_eval_run_records_http_target_failure(monkeypatch) -> None:
    client = TestClient(create_app())
    dataset_id = _create_dataset_with_case(client)

    def fake_send(request, follow_redirects=False):
        assert follow_redirects is False
        return httpx.Response(500, request=request, json={"error": "boom"})

    _patch_external_send(monkeypatch, fake_send)

    response = client.post(
        "/v1/eval-runs",
        json={
            "dataset_id": dataset_id,
            "target": {"kind": "http", "url": "http://agent.test/run"},
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "queued"
    assert _drain_eval_queue() == 1
    read_body = client.get(f"/v1/eval-runs/{body['id']}", headers=AUTH_HEADERS).json()
    assert read_body["pass_rate"] == 0.0
    assert read_body["results"][0]["passed"] is False
    assert read_body["results"][0]["failures"][0]["dimension"] == "replay"


def test_eval_run_rejects_script_target_by_default() -> None:
    client = TestClient(create_app())
    dataset_id = _create_dataset_with_case(client)

    response = client.post(
        "/v1/eval-runs",
        json={
            "dataset_id": dataset_id,
            "target": {"kind": "script", "command": ["python", "agent.py"]},
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Script replay targets are disabled"


def test_eval_run_blocks_http_target_ssrf(monkeypatch) -> None:
    client = TestClient(create_app())
    dataset_id = _create_dataset_with_case(client)
    monkeypatch.setenv("EVAL_HTTP_TARGET_ALLOWLIST", "169.254.169.254")
    get_settings.cache_clear()

    response = client.post(
        "/v1/eval-runs",
        json={
            "dataset_id": dataset_id,
            "target": {"kind": "http", "url": "http://169.254.169.254/latest/meta-data"},
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "HTTP target resolves to a blocked network"
    get_settings.cache_clear()


def test_eval_run_rejects_http_target_without_allowlist() -> None:
    client = TestClient(create_app())
    dataset_id = _create_dataset_with_case(client)

    response = client.post(
        "/v1/eval-runs",
        json={
            "dataset_id": dataset_id,
            "target": {"kind": "http", "url": "http://example.com/run"},
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "HTTP target host is not in the egress allowlist"


def test_eval_run_allows_explicit_local_target_in_development(monkeypatch) -> None:
    client = TestClient(create_app())
    dataset_id = _create_dataset_with_case(client)
    monkeypatch.setenv("EVAL_HTTP_TARGET_ALLOWLIST", "http://127.0.0.1:3001/api/eval/workflow")
    get_settings.cache_clear()

    response = client.post(
        "/v1/eval-runs",
        json={
            "dataset_id": dataset_id,
            "target": {"kind": "http", "url": "http://127.0.0.1:3001/api/eval/workflow"},
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 202
    get_settings.cache_clear()


def test_eval_run_rejects_local_target_query_bypass(monkeypatch) -> None:
    client = TestClient(create_app())
    dataset_id = _create_dataset_with_case(client)
    monkeypatch.setenv("EVAL_HTTP_TARGET_ALLOWLIST", "http://127.0.0.1:3001/api/eval/workflow")
    get_settings.cache_clear()

    response = client.post(
        "/v1/eval-runs",
        json={
            "dataset_id": dataset_id,
            "target": {"kind": "http", "url": "http://127.0.0.1:3001/api/eval/workflow?debug=1"},
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "HTTP target host is not in the egress allowlist"
    get_settings.cache_clear()


def test_eval_run_rejects_sensitive_target_headers() -> None:
    client = TestClient(create_app())
    dataset_id = _create_dataset_with_case(client)

    response = client.post(
        "/v1/eval-runs",
        json={
            "dataset_id": dataset_id,
            "target": {
                "kind": "http",
                "url": "http://agent.test/run",
                "headers": {"X-Eval-Bridge-Key": "secret"},
            },
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 422


def test_eval_run_secret_ref_does_not_persist_secret(monkeypatch) -> None:
    client = TestClient(create_app())
    dataset_id = _create_dataset_with_case(client)
    monkeypatch.setenv(
        "EVAL_HTTP_TARGET_SECRET_REFS_JSON",
        '{"saas-local":{"X-Eval-Bridge-Key":"super-secret-bridge-key"}}',
    )
    get_settings.cache_clear()

    response = client.post(
        "/v1/eval-runs",
        json={
            "dataset_id": dataset_id,
            "target": {
                "kind": "http",
                "url": "http://agent.test/run",
                "secret_ref": "saas-local",
            },
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 202
    with SessionLocal() as session:
        job = session.scalars(select(EvalJob)).first()
        assert job is not None
        assert "super-secret-bridge-key" not in json.dumps(job.job_payload)
        assert job.job_payload["target"]["secret_ref"] == "saas-local"
    get_settings.cache_clear()


def test_eval_run_rejects_inline_judge_api_key() -> None:
    client = TestClient(create_app())
    dataset_id = _create_dataset_with_case(client, expected_tools=[])

    response = client.post(
        "/v1/eval-runs",
        json={
            "dataset_id": dataset_id,
            "target": {"kind": "http", "url": "http://agent.test/run"},
            "judge": {
                "provider": "openai",
                "model": "gpt-test",
                "api_key": "judge-key",
                "base_url": "http://judge.test/v1",
            },
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 422


def test_eval_run_uses_llm_judge_secret_ref_and_pinned_egress(monkeypatch) -> None:
    client = TestClient(create_app())
    dataset_id = _create_dataset_with_case(client, expected_tools=[])
    monkeypatch.setenv("EVAL_HTTP_TARGET_ALLOWLIST", "judge.example.com")
    monkeypatch.setenv(
        "EVAL_JUDGE_SECRET_REFS_JSON",
        '{"judge-main":{"api_key":"sk_live_secret_judge_key"}}',
    )
    get_settings.cache_clear()
    original_getaddrinfo = socket.getaddrinfo
    judge_requests = []

    def fake_getaddrinfo(host, *args, **kwargs):
        if host == "judge.example.com":
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]
        return original_getaddrinfo(host, *args, **kwargs)

    def fake_send(request, follow_redirects=False):
        assert follow_redirects is False
        if request.url.host == "agent.test":
            return httpx.Response(200, request=request, json={"answer": "ok", "status": "ok"})
        judge_requests.append({"url": str(request.url), "headers": dict(request.headers)})
        return httpx.Response(
            200,
            request=request,
            json={
                "choices": [
                    {"message": {"content": '{"score": 0.75, "explanation": "mostly correct"}'}}
                ]
            },
        )

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    _patch_external_send(monkeypatch, fake_send)

    response = client.post(
        "/v1/eval-runs",
        json={
            "dataset_id": dataset_id,
            "target": {"kind": "http", "url": "http://agent.test/run"},
            "judge": {
                "provider": "openai",
                "model": "gpt-test",
                "secret_ref": "judge-main",
                "base_url": "http://judge.example.com/v1",
            },
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "queued"
    assert _drain_eval_queue() == 1
    read_body = client.get(f"/v1/eval-runs/{body['id']}", headers=AUTH_HEADERS).json()
    result = read_body["results"][0]
    assert read_body["judge_provider"] == "openai"
    assert read_body["judge_version"] == "gpt-test"
    assert result["scores"]["task_completion"] == 0.75
    assert result["explanation"] == "mostly correct"
    assert "judge_prompt" not in result
    assert "judge_response" not in result
    assert judge_requests[0]["url"] == "http://93.184.216.34/v1/chat/completions"
    assert judge_requests[0]["headers"]["host"] == "judge.example.com"
    assert judge_requests[0]["headers"]["authorization"] == "Bearer sk_live_secret_judge_key"
    with SessionLocal() as session:
        job = session.scalars(select(EvalJob)).first()
        stored_result = session.scalars(select(EvalResult)).first()
        assert job is not None
        assert stored_result is not None
        assert "sk_live_secret_judge_key" not in json.dumps(job.job_payload)
        assert "sk_live_secret_judge_key" not in json.dumps(stored_result.judge_response)
        assert stored_result.judge_prompt.startswith("[redacted] sha256=")
        assert stored_result.judge_response["stored"] is False
    get_settings.cache_clear()


def test_eval_run_does_not_return_raw_output_or_judge_artifacts(monkeypatch) -> None:
    client = TestClient(create_app())
    dataset_id = _create_dataset_with_case(client, expected_tools=[])
    monkeypatch.setenv(
        "EVAL_JUDGE_SECRET_REFS_JSON",
        '{"judge-main":{"api_key":"sk_live_secret_judge_key"}}',
    )
    get_settings.cache_clear()

    def fake_send(request, follow_redirects=False):
        assert follow_redirects is False
        if request.url.host == "agent.test":
            return httpx.Response(
                200,
                request=request,
                json={"answer": "email alice@example.com", "status": "ok"},
            )
        return httpx.Response(
            200,
            request=request,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"score": 1, "explanation": "sent to bob@example.com"}'
                        }
                    }
                ]
            },
        )

    _patch_external_send(monkeypatch, fake_send)

    response = client.post(
        "/v1/eval-runs",
        json={
            "dataset_id": dataset_id,
            "target": {"kind": "http", "url": "http://agent.test/run"},
            "judge": {
                "provider": "openai",
                "model": "gpt-test",
                "secret_ref": "judge-main",
                "base_url": "http://judge.test/v1",
            },
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 202
    body = response.json()
    assert _drain_eval_queue() == 1
    read_body = client.get(f"/v1/eval-runs/{body['id']}", headers=AUTH_HEADERS).json()
    result = read_body["results"][0]
    serialized = json.dumps(result)
    assert "alice@example.com" not in serialized
    assert "bob@example.com" not in serialized
    assert "judge_prompt" not in result
    assert "judge_response" not in result
    assert result["output"]["artifact"]["stored"] is False
    get_settings.cache_clear()


def test_eval_run_rejects_test_target_bypass_in_production(monkeypatch) -> None:
    monkeypatch.setenv("DEPLOYMENT_ENVIRONMENT", "production")
    monkeypatch.setenv("REDACTION_ENABLED", "true")
    monkeypatch.setenv("EVAL_EXECUTION_BACKEND", "durable_queue")
    monkeypatch.setenv("API_KEY_HASH_PEPPER", "rotated-production-pepper-with-enough-entropy")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://agentops_prod:rotated@db.internal:5432/agentops")
    get_settings.cache_clear()
    with SessionLocal() as session:
        api_key = session.get(ApiKey, DEV_API_KEY_ID)
        assert api_key is not None
        api_key.key_hash = hash_api_key(AUTH_HEADERS["X-API-Key"])
        session.commit()
    client = TestClient(create_app())
    dataset_id = _create_dataset_with_case(client)

    response = client.post(
        "/v1/eval-runs",
        json={
            "dataset_id": dataset_id,
            "target": {"kind": "http", "url": "http://agent.test/run"},
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "HTTP target host is not in the egress allowlist"
    get_settings.cache_clear()


def test_eval_report_demo_fallback_is_disabled() -> None:
    client = TestClient(create_app())

    response = client.get("/v1/eval-runs/eval_run_demo_001", headers=AUTH_HEADERS)

    assert response.status_code == 404


def test_eval_run_can_be_cancelled_before_worker_claims_it() -> None:
    client = TestClient(create_app())
    dataset_id = _create_dataset_with_case(client)

    response = client.post(
        "/v1/eval-runs",
        json={
            "dataset_id": dataset_id,
            "target": {"kind": "http", "url": "http://agent.test/run"},
        },
        headers=AUTH_HEADERS,
    )
    body = response.json()
    cancel_response = client.post(f"/v1/eval-runs/{body['id']}/cancel", headers=AUTH_HEADERS)

    assert response.status_code == 202
    assert cancel_response.status_code == 200
    assert cancel_response.json()["status"] == "cancelled"
    assert _drain_eval_queue() == 0


def _create_dataset_with_case(
    client: TestClient,
    expected_tools: list[str] | None = None,
) -> str:
    create_response = client.post(
        "/v1/eval-datasets",
        json={"name": "Replay Regression", "version": "v1", "metadata": {}},
        headers=AUTH_HEADERS,
    )
    dataset_id = create_response.json()["id"]
    case_response = client.post(
        f"/v1/eval-datasets/{dataset_id}/cases",
        json={
            "name": "Refund case",
            "input": {"question": "refund?"},
            "expected_tools": expected_tools if expected_tools is not None else ["lookup_order"],
        },
        headers=AUTH_HEADERS,
    )
    assert case_response.status_code == 201
    return dataset_id


def _drain_eval_queue() -> int:
    processed = 0
    while True:
        with SessionLocal() as session:
            job = EvalQueueService(session).process_next_job("test-worker")
            if job is None:
                return processed
            processed += 1


def _patch_external_send(monkeypatch, handler) -> None:
    original_send = httpx.Client.send

    def fake_send(self, request, *args, **kwargs):
        if request.url.host == "testserver":
            return original_send(self, request, *args, **kwargs)
        return handler(request, follow_redirects=kwargs.get("follow_redirects", False))

    monkeypatch.setattr(httpx.Client, "send", fake_send)
