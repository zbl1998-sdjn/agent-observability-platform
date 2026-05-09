from __future__ import annotations

import json

import httpx

from agentops_api.core.config import get_settings
from agentops_api.evals.judge import MockJudgeProvider
from agentops_api.schemas.evals import EvalJudgeConfig
from agentops_api.services.egress import prepare_http_egress_target

DEFAULT_PROMPT_TEMPLATE = """Score this agent replay from 0 to 1.

Return only JSON with keys: score, explanation.

Case:
{case}

Trace detail:
{trace_detail}
"""


class LlmJudgeProvider:
    def __init__(self, config: EvalJudgeConfig) -> None:
        self.name = config.provider
        self.version = config.model
        self._config = config
        self.last_prompt = ""
        self.last_response: dict = {}

    def score_task_completion(self, case: dict, trace_detail: dict) -> tuple[float, str]:
        self.last_prompt = self._build_prompt(case, trace_detail)
        prepared = prepare_http_egress_target(
            f"{self._base_url()}/chat/completions",
            self._headers(),
        )
        with httpx.Client(follow_redirects=False) as client:
            request = client.build_request(
                "POST",
                prepared.connect_url,
                headers=prepared.headers,
                json={
                    "model": self._config.model,
                    "messages": [{"role": "user", "content": self.last_prompt}],
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                },
                timeout=self._config.timeout_seconds,
                extensions=prepared.extensions,
            )
            response = client.send(request, follow_redirects=False)
        response.raise_for_status()
        self.last_response = response.json()
        payload = self._parse_content(self.last_response)
        return _coerce_score(payload.get("score")), str(payload.get("explanation", ""))

    def _build_prompt(self, case: dict, trace_detail: dict) -> str:
        template = self._config.prompt_template or DEFAULT_PROMPT_TEMPLATE
        return template.format(
            case=json.dumps(case, ensure_ascii=False, sort_keys=True),
            trace_detail=json.dumps(trace_detail, ensure_ascii=False, sort_keys=True),
        )

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        headers.update(_judge_secret_headers(self._config))
        return headers

    def _base_url(self) -> str:
        if self._config.base_url:
            return self._config.base_url.rstrip("/")
        if self._config.provider == "deepseek":
            return "https://api.deepseek.com"
        return "https://api.openai.com/v1"

    def _parse_content(self, response: dict) -> dict:
        choices = response.get("choices", [])
        if not choices:
            return {"score": 0, "explanation": "Judge response had no choices."}
        message = choices[0].get("message", {})
        content = message.get("content", "{}")
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            return {"score": 0, "explanation": content}
        return parsed if isinstance(parsed, dict) else {"score": 0, "explanation": str(parsed)}


def build_judge_provider(config: EvalJudgeConfig):
    if config.provider == "mock":
        return MockJudgeProvider()
    if config.secret_ref is None:
        raise ValueError("LLM judge secret_ref is required")
    return LlmJudgeProvider(config)


def _judge_secret_headers(config: EvalJudgeConfig) -> dict[str, str]:
    if config.secret_ref is None:
        return {}
    try:
        refs = json.loads(get_settings().eval_judge_secret_refs_json or "{}")
    except json.JSONDecodeError as exc:
        raise ValueError("LLM judge secret refs are misconfigured") from exc
    if not isinstance(refs, dict):
        raise ValueError("LLM judge secret refs are misconfigured")
    raw_secret = refs.get(config.secret_ref)
    if not isinstance(raw_secret, dict):
        raise ValueError("LLM judge secret ref is not configured")
    api_key = raw_secret.get("api_key")
    if not isinstance(api_key, str) or not api_key:
        raise ValueError("LLM judge secret ref api_key is invalid")
    if "\r" in api_key or "\n" in api_key:
        raise ValueError("LLM judge secret ref api_key is invalid")
    return {"Authorization": f"Bearer {api_key}"}


def _coerce_score(value: object) -> float:
    if isinstance(value, int | float):
        return max(0.0, min(float(value), 1.0))
    if isinstance(value, str):
        try:
            return max(0.0, min(float(value), 1.0))
        except ValueError:
            return 0.0
    return 0.0
