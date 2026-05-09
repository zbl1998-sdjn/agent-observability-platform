from __future__ import annotations

import hashlib
import json
import shlex
import subprocess
import time
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agentops_api.core.config import get_settings
from agentops_api.db.models import EvalCase, EvalDataset, EvalResult, EvalRun, Trace
from agentops_api.evals.llm_judge import build_judge_provider
from agentops_api.evals.scoring import DIMENSIONS, score_case
from agentops_api.schemas.evals import EvalJudgeConfig, EvalRunCreate, EvalRunTarget
from agentops_api.services.egress import prepare_http_egress_target, validate_http_egress_url
from agentops_api.services.privacy import redact_data


class OfflineReplayRunner:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_run(self, project_id: str, request: EvalRunCreate) -> EvalRun:
        dataset = self._get_dataset(project_id, request.dataset_id)
        self._validate_target(request.target)
        judge = build_judge_provider(request.judge)
        case_count = self.db.scalar(
            select(func.count(EvalCase.id)).where(EvalCase.dataset_id == dataset.id)
        )
        run = EvalRun(
            project_id=project_id,
            dataset_id=dataset.id,
            judge_provider=judge.name,
            judge_version=judge.version,
            status="queued",
            score_summary={"target_kind": request.target.kind, "case_count": case_count or 0},
            run_metadata={
                **self._target_metadata(request.target),
                **self._judge_metadata(request.judge),
            },
        )
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        return run

    def execute_run(
        self,
        project_id: str,
        run_id: str,
        request: EvalRunCreate,
        deadline: datetime | None = None,
        should_cancel: Callable[[], bool] | None = None,
    ) -> EvalRun:
        run = self.db.get(EvalRun, run_id)
        if run is None or run.project_id != project_id:
            raise ValueError("Eval run not found")
        dataset = self._get_dataset(project_id, request.dataset_id)
        judge = build_judge_provider(request.judge)
        cases = list(
            self.db.scalars(
                select(EvalCase)
                .where(EvalCase.dataset_id == dataset.id)
                .order_by(EvalCase.created_at, EvalCase.id)
            ).all()
        )
        run.status = "running"
        run.started_at = datetime.now(UTC)
        self.db.flush()

        passed = 0
        score_totals = {dimension: 0.0 for dimension in DIMENSIONS}
        for case in cases:
            if should_cancel is not None and should_cancel():
                run.status = "cancelled"
                run.ended_at = datetime.now(UTC)
                run.score_summary = {**(run.score_summary or {}), "cancelled": True}
                self.db.commit()
                self.db.refresh(run)
                return run
            if deadline is not None and datetime.now(UTC) >= deadline:
                raise TimeoutError("Eval job exceeded timeout")
            result = self._run_case(project_id, run.id, dataset, case, request.target, judge)
            if not result.failures:
                passed += 1
            for dimension in DIMENSIONS:
                score_totals[dimension] += float(result.scores.get(dimension, 0.0))
            self.db.add(result)

        run.ended_at = datetime.now(UTC)
        run.status = "completed"
        run.pass_rate = Decimal(str(round(passed / len(cases), 4))) if cases else Decimal("0")
        run.score_summary = {
            **run.score_summary,
            "passed": passed,
            "failed": len(cases) - passed,
            **{
                dimension: round(score_totals[dimension] / len(cases), 4) if cases else 0.0
                for dimension in DIMENSIONS
            },
        }
        self.db.commit()
        self.db.refresh(run)
        return run

    def fail_run(self, project_id: str, run_id: str, message: str, *, commit: bool = True) -> None:
        run = self.db.get(EvalRun, run_id)
        if run is None or run.project_id != project_id:
            return
        run.status = "failed"
        run.ended_at = datetime.now(UTC)
        run.score_summary = {**(run.score_summary or {}), "error": message}
        if commit:
            self.db.commit()

    def _run_case(
        self,
        project_id: str,
        run_id: str,
        dataset: EvalDataset,
        case: EvalCase,
        target: EvalRunTarget,
        judge,
    ) -> EvalResult:
        started = time.perf_counter()
        try:
            output = self._invoke_target(dataset, case, target)
            latency_ms = int((time.perf_counter() - started) * 1000)
            trace_id = self._resolve_trace_id(project_id, output)
            score = score_case(
                self._case_payload(case),
                self._trace_detail_from_output(output, latency_ms),
                judge,
            )
            return EvalResult(
                eval_run_id=run_id,
                eval_case_id=case.id,
                trace_id=trace_id,
                scores={**score["scores"], "latency_ms": latency_ms},
                failures=redact_data(score["failures"]),
                explanation=redact_data(score["explanation"]),
                output=self._safe_output_artifact(output),
                judge_prompt=self._safe_text_artifact(getattr(judge, "last_prompt", "")),
                judge_response=self._safe_json_artifact(getattr(judge, "last_response", {})),
            )
        except Exception as exc:
            latency_ms = int((time.perf_counter() - started) * 1000)
            return EvalResult(
                eval_run_id=run_id,
                eval_case_id=case.id,
                scores={
                    **{dimension: 0.0 for dimension in DIMENSIONS},
                    "latency_ms": latency_ms,
                },
                failures=redact_data([{"dimension": "replay", "message": str(exc)}]),
                explanation=redact_data(str(exc)),
                output={},
                judge_prompt=self._safe_text_artifact(getattr(judge, "last_prompt", "")),
                judge_response=self._safe_json_artifact(getattr(judge, "last_response", {})),
            )

    def _invoke_target(
        self,
        dataset: EvalDataset,
        case: EvalCase,
        target: EvalRunTarget,
    ) -> dict:
        payload = {
            "dataset_id": dataset.id,
            "dataset_name": dataset.name,
            "case_id": case.id,
            "case_name": case.name,
            "input": case.input,
        }
        if target.kind == "http":
            if target.url is None:
                raise ValueError("HTTP replay target requires url")
            prepared = prepare_http_egress_target(target.url, self._target_headers(target))
            with httpx.Client(follow_redirects=False) as client:
                request = client.build_request(
                    "POST",
                    prepared.connect_url,
                    json=payload,
                    headers=prepared.headers,
                    timeout=target.timeout_seconds,
                    extensions=prepared.extensions,
                )
                response = client.send(request, follow_redirects=False)
            response.raise_for_status()
            return self._response_json(response)
        if not get_settings().eval_script_targets_enabled:
            raise ValueError("Script replay targets are disabled")
        if not target.command:
            raise ValueError("Script replay target requires command")
        self._validate_script_command(target.command)
        completed = subprocess.run(
            target.command,
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            timeout=target.timeout_seconds,
            check=False,
        )
        if completed.returncode != 0:
            stderr = completed.stderr.strip() or "script failed"
            raise RuntimeError(stderr)
        return self._loads_json(completed.stdout)

    def _validate_target(self, target: EvalRunTarget) -> None:
        if target.kind == "http":
            if target.url is None:
                raise ValueError("HTTP replay target requires url")
            validate_http_egress_url(target.url)
            self._target_headers(target)
            return
        if not get_settings().eval_script_targets_enabled:
            raise ValueError("Script replay targets are disabled")
        if not target.command:
            raise ValueError("Script replay target requires command")
        self._validate_script_command(target.command)

    def _validate_script_command(self, command: list[str]) -> None:
        if get_settings().deployment_environment == "production":
            raise ValueError("Script replay targets are not allowed in production")
        allowlist = {
            value.strip()
            for value in get_settings().eval_script_command_allowlist.split(",")
            if value.strip()
        }
        command_key = shlex.join(command)
        if not allowlist or command_key not in allowlist:
            raise ValueError("Script replay command is not allowed")

    def _target_headers(self, target: EvalRunTarget) -> dict[str, str]:
        headers = dict(target.headers)
        if target.secret_ref is None:
            return headers
        try:
            refs = json.loads(get_settings().eval_http_target_secret_refs_json or "{}")
        except json.JSONDecodeError as exc:
            raise ValueError("HTTP target secret refs are misconfigured") from exc
        if not isinstance(refs, dict):
            raise ValueError("HTTP target secret refs are misconfigured")
        raw_headers = refs.get(target.secret_ref)
        if not isinstance(raw_headers, dict):
            raise ValueError("HTTP target secret ref is not configured")
        for name, value in raw_headers.items():
            if not isinstance(name, str) or not isinstance(value, str):
                raise ValueError("HTTP target secret ref headers are invalid")
            if any(char in name for char in "\r\n:") or "\r" in value or "\n" in value:
                raise ValueError("HTTP target secret ref headers are invalid")
            headers[name] = value
        return headers

    def _response_json(self, response: httpx.Response) -> dict:
        try:
            body = response.json()
        except json.JSONDecodeError:
            return {"text": response.text}
        return body if isinstance(body, dict) else {"value": body}

    def _loads_json(self, value: str) -> dict:
        try:
            body = json.loads(value)
        except json.JSONDecodeError:
            return {"text": value}
        return body if isinstance(body, dict) else {"value": body}

    def _resolve_trace_id(self, project_id: str, output: dict) -> str | None:
        trace_external_id = output.get("trace_id") or output.get("trace_external_id")
        if not isinstance(trace_external_id, str):
            return None
        return self.db.scalar(
            select(Trace.id).where(
                Trace.project_id == project_id,
                Trace.external_id == trace_external_id,
            )
        )

    def _trace_detail_from_output(self, output: dict, latency_ms: int) -> dict:
        trace = output.get("trace")
        if not isinstance(trace, dict):
            trace = {"status": output.get("status", "ok"), "duration_ms": latency_ms}
        trace.setdefault("duration_ms", latency_ms)
        trace.setdefault("status", "ok")
        tool_calls = output.get("tool_calls", [])
        return {
            "trace": trace,
            "tool_calls": tool_calls if isinstance(tool_calls, list) else [],
            "output": output,
        }

    def _case_payload(self, case: EvalCase) -> dict:
        return {
            "id": case.id,
            "name": case.name,
            "input": case.input,
            "expected_tools": case.expected_tools,
            "expected_arguments": case.expected_arguments,
            "assertions": case.assertions,
        }

    def _get_dataset(self, project_id: str, dataset_id: str) -> EvalDataset:
        dataset = self.db.get(EvalDataset, dataset_id)
        if dataset is None or dataset.project_id != project_id:
            raise ValueError("Eval dataset not found")
        return dataset

    def _target_metadata(self, target: EvalRunTarget) -> dict:
        if target.kind == "http":
            return {"target": {"kind": "http", "url": target.url, "secret_ref": target.secret_ref}}
        return {"target": {"kind": "script", "command": target.command}}

    def _judge_metadata(self, judge: EvalJudgeConfig) -> dict:
        return {
            "judge": {
                "provider": judge.provider,
                "model": judge.model,
                "base_url": judge.base_url,
                "secret_ref": judge.secret_ref,
                "prompt_template": "custom" if judge.prompt_template else "default",
            }
        }

    def _safe_output_artifact(self, output: dict) -> dict:
        trace = output.get("trace") if isinstance(output.get("trace"), dict) else {}
        tool_calls = output.get("tool_calls", [])
        return {
            "trace_id": _string_or_none(output.get("trace_id")),
            "trace_external_id": _string_or_none(output.get("trace_external_id")),
            "status": _string_or_none(output.get("status") or trace.get("status")),
            "trace": {
                "status": _string_or_none(trace.get("status")),
                "duration_ms": (
                    trace.get("duration_ms") if isinstance(trace.get("duration_ms"), int) else None
                ),
            },
            "tool_calls": [
                {
                    "tool_name": _string_or_none(call.get("tool_name")),
                    "status": _string_or_none(call.get("status")),
                }
                for call in tool_calls
                if isinstance(call, dict)
            ],
            "artifact": self._safe_json_artifact(redact_data(output)),
        }

    def _safe_text_artifact(self, value: str) -> str:
        if not value:
            return ""
        digest = hashlib.sha256(value.encode("utf-8")).hexdigest()
        return f"[redacted] sha256={digest} bytes={len(value.encode('utf-8'))}"

    def _safe_json_artifact(self, value: object) -> dict:
        serialized = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
        return {
            "stored": False,
            "sha256": hashlib.sha256(serialized.encode("utf-8")).hexdigest(),
            "bytes": len(serialized.encode("utf-8")),
        }


def _string_or_none(value: object) -> str | None:
    return value if isinstance(value, str) else None
