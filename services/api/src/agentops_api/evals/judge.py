from typing import Protocol


class JudgeProvider(Protocol):
    name: str
    version: str

    def score_task_completion(self, case: dict, trace_detail: dict) -> tuple[float, str]:
        raise NotImplementedError


class MockJudgeProvider:
    name = "mock"
    version = "deterministic-v1"

    def score_task_completion(self, case: dict, trace_detail: dict) -> tuple[float, str]:
        _ = case
        trace_status = trace_detail.get("trace", {}).get("status")
        if trace_status == "ok":
            return 1.0, "Trace completed without runtime error."
        return 0.0, "Trace did not complete cleanly."
