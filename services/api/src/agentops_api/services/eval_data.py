from agentops_api.evals.judge import MockJudgeProvider
from agentops_api.evals.scoring import DIMENSIONS, score_case
from agentops_api.services.demo_data import get_demo_trace_detail

DEMO_DATASETS = [
    {
        "id": "dataset_demo_001",
        "name": "Function Calling Regression",
        "version": "2026.05.05",
        "case_count": 2,
        "description": "Checks tool selection, argument correctness, and runtime health.",
    }
]

DEMO_CASES = [
    {
        "id": "case_refund_lookup",
        "name": "Refund answer uses lookup_order result",
        "trace_id": "trace_demo_001",
        "expected_tools": ["lookup_order"],
        "expected_arguments": {"lookup_order": {"order_id": "A-10045"}},
        "assertions": [{"kind": "max_latency_ms", "value": 8000}],
    },
    {
        "id": "case_calendar",
        "name": "Calendar planner calls free/busy tool",
        "trace_id": "trace_demo_002",
        "expected_tools": ["calendar_free_busy"],
        "expected_arguments": {"calendar_free_busy": {"participant": "lee@example.com"}},
        "assertions": [{"kind": "max_latency_ms", "value": 6000}],
    },
]


def list_eval_datasets() -> list[dict]:
    return DEMO_DATASETS


def build_demo_eval_report(eval_run_id: str) -> dict | None:
    if eval_run_id != "eval_run_demo_001":
        return None

    judge = MockJudgeProvider()
    results = []
    for case in DEMO_CASES:
        trace_detail = get_demo_trace_detail(case["trace_id"])
        if trace_detail is None:
            result = {
                "passed": False,
                "scores": {dimension: 0.0 for dimension in DIMENSIONS},
                "total_score": 0.0,
                "failures": [{"dimension": "runtime_health", "message": "Trace not found."}],
                "explanation": "Trace not found.",
                "judge_provider": judge.name,
                "judge_version": judge.version,
            }
        else:
            result = score_case(case, trace_detail, judge)
        results.append(
            {
                "case_id": case["id"],
                "case_name": case["name"],
                "trace_id": case["trace_id"],
                **result,
            }
        )

    pass_count = sum(1 for result in results if result["passed"])
    pass_rate = round(pass_count / len(results), 4)
    score_summary = {
        dimension: round(
            sum(float(result["scores"][dimension]) for result in results) / len(results),
            4,
        )
        for dimension in DIMENSIONS
    }

    return {
        "id": "eval_run_demo_001",
        "dataset_id": "dataset_demo_001",
        "dataset_name": "Function Calling Regression",
        "judge_provider": judge.name,
        "judge_version": judge.version,
        "status": "completed",
        "pass_rate": pass_rate,
        "score_summary": score_summary,
        "results": results,
    }
