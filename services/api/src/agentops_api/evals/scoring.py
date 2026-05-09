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
    failures: list[dict] = []
    scores = {dimension: 1.0 for dimension in DIMENSIONS}

    _score_expected_tools(case, tool_calls, scores, failures)
    _score_expected_arguments(case, tool_calls, scores, failures)
    _score_assertions(case, trace_detail, tool_calls, scores, failures)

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


def _score_expected_tools(
    case: dict,
    tool_calls: list[dict],
    scores: dict,
    failures: list[dict],
) -> None:
    expected_tools = case.get("expected_tools", [])
    actual_tool_names = [call.get("tool_name") for call in tool_calls]
    missing_tools = [tool for tool in expected_tools if tool not in actual_tool_names]
    if missing_tools:
        scores["tool_selection"] = 0.0
        failures.append(
            {"dimension": "tool_selection", "message": f"Missing tools: {missing_tools}"}
        )


def _score_expected_arguments(
    case: dict,
    tool_calls: list[dict],
    scores: dict,
    failures: list[dict],
) -> None:
    for tool_name, expected_args in case.get("expected_arguments", {}).items():
        actual = _find_tool_call(tool_calls, tool_name)
        if actual is None or actual.get("arguments") != expected_args:
            scores["argument_correctness"] = 0.0
            failures.append(
                {
                    "dimension": "argument_correctness",
                    "message": f"Arguments for {tool_name} did not match expected values.",
                }
            )


def _score_assertions(
    case: dict,
    trace_detail: dict,
    tool_calls: list[dict],
    scores: dict,
    failures: list[dict],
) -> None:
    trace = trace_detail.get("trace", {})
    for assertion in case.get("assertions", []):
        kind = assertion.get("kind")
        if kind == "max_latency_ms":
            _assert_max_latency(assertion, trace, scores, failures)
        elif kind == "status":
            _assert_status(assertion, trace, scores, failures)
        elif kind == "tool_selected":
            _assert_tool_selected(assertion, tool_calls, scores, failures)
        elif kind == "tool_arguments":
            _assert_tool_arguments(assertion, tool_calls, scores, failures)
        elif kind == "jsonpath_equals":
            _assert_jsonpath(assertion, trace_detail, "task_completion", scores, failures)
        elif kind == "result_jsonpath_equals":
            _assert_jsonpath(assertion, trace_detail, "task_completion", scores, failures)
        elif kind == "tool_result_jsonpath_equals":
            _assert_tool_result_jsonpath(assertion, tool_calls, scores, failures)


def _assert_max_latency(assertion: dict, trace: dict, scores: dict, failures: list[dict]) -> None:
    if trace.get("duration_ms", 0) > assertion["value"]:
        scores["runtime_health"] = 0.0
        failures.append(
            {"dimension": "runtime_health", "message": "Trace exceeded latency budget."}
        )


def _assert_status(assertion: dict, trace: dict, scores: dict, failures: list[dict]) -> None:
    expected = assertion.get("value")
    if trace.get("status") != expected:
        scores["runtime_health"] = 0.0
        failures.append(
            {"dimension": "runtime_health", "message": f"Expected status {expected}."}
        )


def _assert_tool_selected(
    assertion: dict,
    tool_calls: list[dict],
    scores: dict,
    failures: list[dict],
) -> None:
    expected = assertion.get("tool_name") or assertion.get("value")
    actual_tool_names = [call.get("tool_name") for call in tool_calls]
    if expected not in actual_tool_names:
        scores["tool_selection"] = 0.0
        failures.append({"dimension": "tool_selection", "message": f"Missing tool: {expected}"})


def _assert_tool_arguments(
    assertion: dict,
    tool_calls: list[dict],
    scores: dict,
    failures: list[dict],
) -> None:
    tool_name = assertion.get("tool_name")
    expected = assertion.get("arguments") or assertion.get("value")
    actual = _find_tool_call(tool_calls, tool_name)
    if actual is None or actual.get("arguments") != expected:
        scores["argument_correctness"] = 0.0
        failures.append(
            {
                "dimension": "argument_correctness",
                "message": f"Arguments for {tool_name} did not match expected values.",
            }
        )


def _assert_jsonpath(
    assertion: dict,
    trace_detail: dict,
    dimension: str,
    scores: dict,
    failures: list[dict],
) -> None:
    source = assertion.get("source", "output")
    if assertion.get("kind") == "jsonpath_equals":
        source = assertion.get("source", "trace")
    root = trace_detail.get(source, {})
    expected = assertion.get("value")
    actual = jsonpath_get(root, assertion["path"])
    if actual != expected:
        scores[dimension] = 0.0
        failures.append(
            {
                "dimension": dimension,
                "message": f"{assertion['path']} expected {expected!r}, got {actual!r}.",
            }
        )


def _assert_tool_result_jsonpath(
    assertion: dict,
    tool_calls: list[dict],
    scores: dict,
    failures: list[dict],
) -> None:
    tool_name = assertion.get("tool_name")
    tool_call = _find_tool_call(tool_calls, tool_name)
    actual = (
        None if tool_call is None else jsonpath_get(tool_call.get("result", {}), assertion["path"])
    )
    expected = assertion.get("value")
    if actual != expected:
        scores["tool_result_usage"] = 0.0
        failures.append(
            {
                "dimension": "tool_result_usage",
                "message": (
                    f"{tool_name}.{assertion['path']} expected {expected!r}, got {actual!r}."
                ),
            }
        )


def jsonpath_get(root: object, path: str) -> object:
    if path == "$":
        return root
    current = root
    for token in _jsonpath_tokens(path):
        if isinstance(token, int):
            if not isinstance(current, list) or token >= len(current):
                return None
            current = current[token]
        else:
            if not isinstance(current, dict):
                return None
            current = current.get(token)
    return current


def _jsonpath_tokens(path: str) -> list[str | int]:
    cleaned = path[2:] if path.startswith("$.") else path
    if cleaned.startswith("$"):
        cleaned = cleaned[1:]
    tokens: list[str | int] = []
    for part in [segment for segment in cleaned.split(".") if segment]:
        while "[" in part and part.endswith("]"):
            name, index = part[:-1].split("[", 1)
            if name:
                tokens.append(name)
            tokens.append(int(index))
            part = ""
        if part:
            tokens.append(part)
    return tokens


def _find_tool_call(tool_calls: list[dict], tool_name: str | None) -> dict | None:
    return next((call for call in tool_calls if call.get("tool_name") == tool_name), None)
