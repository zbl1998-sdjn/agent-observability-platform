import time

from agentops_sdk import TraceRecorder


def test_trace_recorder_builds_batch_payload() -> None:
    recorder = TraceRecorder()

    with recorder.start_trace(name="demo", external_id="trace_sdk_001") as trace:
        with trace.start_model_span(name="model", external_id="span_sdk_001") as span:
            span.set_token_usage(input_tokens=10, output_tokens=5)

    payload = recorder.to_batch()

    assert payload["traces"][0]["external_id"] == "trace_sdk_001"
    assert payload["spans"][0]["span_type"] == "model"
    assert payload["spans"][0]["token_usage"] == {"input": 10, "output": 5, "total": 15}


def test_trace_recorder_flushes_batch_in_background() -> None:
    client = FakeClient()
    recorder = TraceRecorder(
        client=client,
        flush_interval_seconds=60,
        max_batch_items=2,
        retry_backoff_seconds=0,
    )

    with recorder.start_trace(name="demo", external_id="trace_background_001"):
        pass
    with recorder.start_trace(name="demo", external_id="trace_background_002"):
        pass

    wait_for(lambda: len(client.payloads) == 1)
    recorder.close()

    assert [trace["external_id"] for trace in client.payloads[0]["traces"]] == [
        "trace_background_001",
        "trace_background_002",
    ]


def test_trace_recorder_retries_failed_background_flush() -> None:
    client = FakeClient(failures_before_success=1)
    recorder = TraceRecorder(
        client=client,
        flush_interval_seconds=60,
        max_batch_items=1,
        max_retries=1,
        retry_backoff_seconds=0,
    )

    with recorder.start_trace(name="demo", external_id="trace_retry_001"):
        pass

    wait_for(lambda: len(client.payloads) == 1)
    recorder.close()

    assert client.calls == 2
    assert client.payloads[0]["traces"][0]["external_id"] == "trace_retry_001"


def test_trace_recorder_close_flushes_remaining_payload() -> None:
    client = FakeClient()
    recorder = TraceRecorder(client=client, flush_interval_seconds=60, max_batch_items=100)

    with recorder.start_trace(name="demo", external_id="trace_close_001"):
        pass
    recorder.close()

    assert client.payloads[0]["traces"][0]["external_id"] == "trace_close_001"


class FakeClient:
    def __init__(self, failures_before_success: int = 0) -> None:
        self.failures_before_success = failures_before_success
        self.calls = 0
        self.payloads = []

    def ingest_batch(self, payload: dict) -> dict:
        self.calls += 1
        if self.calls <= self.failures_before_success:
            raise RuntimeError("temporary failure")
        self.payloads.append(payload)
        return {
            "accepted": {
                "traces": len(payload["traces"]),
                "spans": len(payload["spans"]),
                "tool_calls": len(payload["tool_calls"]),
                "mcp_messages": len(payload["mcp_messages"]),
            },
            "rejected": [],
        }


def wait_for(condition) -> None:
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(0.01)
    raise AssertionError("condition was not met before timeout")
