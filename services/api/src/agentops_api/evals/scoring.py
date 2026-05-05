from agentops_api.evals.judge import JudgeProvider

DIMENSIONS = [
    "tool_selection",
    "argument_correctness",
    "tool_result_usage",
    "task_completion",
    "runtime_health",
]


def score_case(case: dict, trace_detail: dict, judge: JudgeProvider) -> dict:
    tool_calls = trace_detail.get("tool_calls", [])
    expected_tools = case.get("expected_tools", [])
    expected_arguments = case.get("expected_arguments", {})
    actual_tool_names = [call.get("tool_name") for call in tool_calls]

    failures: list[dict] = []
    scores = {dimension: 1.0 for dimension in DIMENSIONS}

    missing_tools = [tool for tool in expected_tools if tool not in actual_tool_names]
    if missing_tools:
        scores["tool_selection"] = 0.0
        failures.append(
            {"dimension": "tool_selection", "message": f"Missing tools: {missing_tools}"}
        )

    for tool_name, expected_args in expected_arguments.items():
        actual = next((call for call in tool_calls if call.get("tool_name") == tool_name), None)
        if actual is None or actual.get("arguments") != expected_args:
            scores["argument_correctness"] = 0.0
            failures.append(
                {
                    "dimension": "argument_correctness",
                    "message": f"Arguments for {tool_name} did not match expected values.",
                }
            )

    trace = trace_detail.get("trace", {})
    for assertion in case.get("assertions", []):
        exceeds_latency_budget = (
            assertion.get("kind") == "max_latency_ms"
            and trace.get("duration_ms", 0) > assertion["value"]
        )
        if exceeds_latency_budget:
            scores["runtime_health"] = 0.0
            failures.append(
                {"dimension": "runtime_health", "message": "Trace exceeded latency budget."}
            )

    task_score, explanation = judge.score_task_completion(case, trace_detail)
    scores["task_completion"] = task_score
    if task_score < 1.0:
        failures.append({"dimension": "task_completion", "message": explanation})

    total_score = sum(scores.values()) / len(scores)
    return {
        "passed": not failures,
        "scores": scores,
        "total_score": round(total_score, 4),
        "failures": failures,
        "explanation": explanation,
        "judge_provider": judge.name,
        "judge_version": judge.version,
    }
