from decimal import Decimal
from types import SimpleNamespace

import pytest

from agentops_sdk import ModelPricing, OpenAIChatCompletionWrapper, TraceRecorder


def test_openai_wrapper_records_response_usage_cost_and_tool_calls() -> None:
    recorder = TraceRecorder()
    client = FakeOpenAIClient(
        response={
            "choices": [
                {
                    "message": {
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "lookup_order",
                                    "arguments": '{"order_id": "A-10045"}',
                                }
                            }
                        ]
                    }
                }
            ],
            "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14},
        }
    )
    wrapper = OpenAIChatCompletionWrapper(
        client=client,
        recorder=recorder,
        trace_external_id="trace_openai_001",
        pricing={
            "gpt-test": ModelPricing(
                input_per_1k=Decimal("0.01"),
                output_per_1k=Decimal("0.03"),
            )
        },
    )

    with recorder.start_trace(name="openai", external_id="trace_openai_001"):
        response = wrapper.create(
            model="gpt-test",
            messages=[{"role": "user", "content": "refund?"}],
            tools=[{"type": "function", "function": {"name": "lookup_order"}}],
        )

    payload = recorder.to_batch()

    assert response == client.response
    assert payload["spans"][0]["attributes"] == {"provider": "openai", "model": "gpt-test"}
    assert payload["spans"][0]["token_usage"] == {"input": 10, "output": 4, "total": 14}
    assert payload["spans"][0]["cost"] == "0.00022"
    assert payload["tool_calls"][0]["tool_name"] == "lookup_order"
    assert payload["tool_calls"][0]["arguments"] == {"order_id": "A-10045"}


def test_openai_wrapper_records_errors_on_failed_request() -> None:
    recorder = TraceRecorder()
    wrapper = OpenAIChatCompletionWrapper(
        client=FakeOpenAIClient(error=RuntimeError("openai failed")),
        recorder=recorder,
        trace_external_id="trace_openai_error",
    )

    with recorder.start_trace(name="openai", external_id="trace_openai_error"):
        with pytest.raises(RuntimeError, match="openai failed"):
            wrapper.create(model="gpt-test", messages=[])

    payload = recorder.to_batch()

    assert payload["spans"][0]["status"] == "error"
    assert payload["spans"][0]["error"] == {"type": "RuntimeError", "message": "openai failed"}


class FakeOpenAIClient:
    def __init__(self, response: dict | None = None, error: Exception | None = None) -> None:
        self.response = response or {"choices": [], "usage": {}}
        self.error = error
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **request: object) -> dict:
        if self.error is not None:
            raise self.error
        return self.response
