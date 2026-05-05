from fastapi.testclient import TestClient

from agentops_api.main import create_app


def test_eval_report_returns_scores_and_trace_links() -> None:
    client = TestClient(create_app())

    response = client.get("/v1/eval-runs/eval_run_demo_001")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == "eval_run_demo_001"
    assert body["judge_provider"] == "mock"
    assert body["results"][0]["trace_id"] == "trace_demo_001"
    assert "tool_selection" in body["results"][0]["scores"]
