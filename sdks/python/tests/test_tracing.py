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
