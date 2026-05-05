import httpx

from agentops_sdk import AgentOpsClient


def test_client_posts_batch_with_api_key(monkeypatch) -> None:
    calls = []

    def fake_post(url, json, headers, timeout):
        calls.append({"url": url, "json": json, "headers": headers, "timeout": timeout})
        return httpx.Response(
            202,
            request=httpx.Request("POST", url),
            json={
                "accepted": {"traces": 1, "spans": 0, "tool_calls": 0, "mcp_messages": 0},
                "rejected": [],
            },
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    client = AgentOpsClient(base_url="http://api.test/", api_key="key")

    result = client.ingest_batch(
        {"traces": [], "spans": [], "tool_calls": [], "mcp_messages": []},
        idempotency_key="batch-1",
    )

    assert result["accepted"]["traces"] == 1
    assert calls[0]["url"] == "http://api.test/v1/traces/batch"
    assert calls[0]["headers"]["X-API-Key"] == "key"
    assert calls[0]["headers"]["Idempotency-Key"] == "batch-1"
