from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from uuid import uuid4

from agentops_sdk.serialization import to_jsonable
from agentops_sdk.tracing import TraceRecorder


@dataclass(frozen=True)
class ModelPricing:
    input_per_1k: Decimal = Decimal("0")
    output_per_1k: Decimal = Decimal("0")


class OpenAIChatCompletionWrapper:
    def __init__(
        self,
        client: object,
        recorder: TraceRecorder,
        trace_external_id: str,
        *,
        provider: str = "openai",
        pricing: dict[str, ModelPricing] | None = None,
    ) -> None:
        self._client = client
        self._recorder = recorder
        self._trace_external_id = trace_external_id
        self._provider = provider
        self._pricing = pricing or {}

    def create(self, **request: object) -> object:
        model = str(request.get("model", "unknown"))
        span_external_id = f"span_openai_{uuid4().hex}"
        with self._recorder.start_span(
            trace_external_id=self._trace_external_id,
            name=f"openai.chat.completions.create:{model}",
            external_id=span_external_id,
            span_type="model",
            input_payload=to_jsonable(request),
            attributes={"provider": self._provider, "model": model},
        ) as span:
            response = self._client.chat.completions.create(**request)
            output = to_jsonable(response)
            span.set_output(output if isinstance(output, dict) else {"response": output})
            usage = _extract_usage(response)
            span.token_usage = usage
            span.cost = str(_estimate_cost(model, usage, self._pricing))
            for tool_call in _extract_tool_calls(response):
                self._recorder.record_tool_call(
                    span_external_id=span_external_id,
                    provider=self._provider,
                    tool_name=tool_call["name"],
                    arguments=tool_call["arguments"],
                    result={},
                )
            return response


def _extract_usage(response: object) -> dict:
    usage = _get(response, "usage") or {}
    input_tokens = _int_value(usage, "prompt_tokens") or _int_value(usage, "input_tokens")
    output_tokens = _int_value(usage, "completion_tokens") or _int_value(usage, "output_tokens")
    total_tokens = _int_value(usage, "total_tokens") or input_tokens + output_tokens
    return {"input": input_tokens, "output": output_tokens, "total": total_tokens}


def _extract_tool_calls(response: object) -> list[dict]:
    tool_calls = []
    for choice in _get(response, "choices") or []:
        message = _get(choice, "message") or {}
        for call in _get(message, "tool_calls") or []:
            function = _get(call, "function") or {}
            name = _get(function, "name") or _get(call, "name") or "unknown_tool"
            arguments = _parse_arguments(
                _get(function, "arguments") or _get(call, "arguments") or {}
            )
            tool_calls.append({"name": str(name), "arguments": arguments})
    return tool_calls


def _estimate_cost(
    model: str,
    usage: dict,
    pricing: dict[str, ModelPricing],
) -> Decimal:
    model_pricing = pricing.get(model)
    if model_pricing is None:
        return Decimal("0")
    input_cost = Decimal(usage["input"]) * model_pricing.input_per_1k / Decimal("1000")
    output_cost = Decimal(usage["output"]) * model_pricing.output_per_1k / Decimal("1000")
    return input_cost + output_cost


def _parse_arguments(arguments: object) -> dict:
    if isinstance(arguments, dict):
        return arguments
    if not isinstance(arguments, str):
        return {"value": to_jsonable(arguments)}
    try:
        parsed = json.loads(arguments)
    except json.JSONDecodeError:
        return {"raw": arguments}
    return parsed if isinstance(parsed, dict) else {"value": parsed}


def _int_value(value: object, key: str) -> int:
    result = _get(value, key)
    return result if isinstance(result, int) else 0


def _get(value: object, key: str) -> object:
    if isinstance(value, dict):
        return value.get(key)
    return getattr(value, key, None)
