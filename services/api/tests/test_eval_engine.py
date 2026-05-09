from agentops_api.evals.judge import MockJudgeProvider
from agentops_api.evals.scoring import jsonpath_get, score_case


def test_score_case_passes_when_tool_and_arguments_match() -> None:
    case = {
        "expected_tools": ["lookup_order"],
        "expected_arguments": {"lookup_order": {"order_id": "A-10045"}},
        "assertions": [{"kind": "max_latency_ms", "value": 8000}],
    }
    trace_detail = {
        "trace": {"duration_ms": 7020, "status": "ok"},
        "tool_calls": [{"tool_name": "lookup_order", "arguments": {"order_id": "A-10045"}}],
    }

    result = score_case(case, trace_detail, MockJudgeProvider())

    assert result["passed"] is True
    assert result["scores"]["tool_selection"] == 1.0
    assert result["scores"]["argument_correctness"] == 1.0


def test_score_case_reports_wrong_arguments() -> None:
    case = {
        "expected_tools": ["lookup_order"],
        "expected_arguments": {"lookup_order": {"order_id": "A-10045"}},
        "assertions": [],
    }
    trace_detail = {
        "trace": {"duration_ms": 1000, "status": "ok"},
        "tool_calls": [{"tool_name": "lookup_order", "arguments": {"order_id": "B-90000"}}],
    }

    result = score_case(case, trace_detail, MockJudgeProvider())

    assert result["passed"] is False
    assert "argument_correctness" in result["failures"][0]["dimension"]


def test_score_case_supports_status_and_jsonpath_assertions() -> None:
    case = {
        "assertions": [
            {"kind": "status", "value": "ok"},
            {
                "kind": "jsonpath_equals",
                "source": "output",
                "path": "$.answer.status",
                "value": "done",
            },
            {"kind": "result_jsonpath_equals", "path": "$.answer.status", "value": "done"},
        ],
    }
    trace_detail = {
        "trace": {"duration_ms": 1000, "status": "ok"},
        "tool_calls": [],
        "output": {"answer": {"status": "done"}},
    }

    result = score_case(case, trace_detail, MockJudgeProvider())

    assert result["passed"] is True
    assert result["scores"]["runtime_health"] == 1.0
    assert result["scores"]["task_completion"] == 1.0


def test_score_case_reports_tool_result_jsonpath_mismatch() -> None:
    case = {
        "assertions": [
            {
                "kind": "tool_result_jsonpath_equals",
                "tool_name": "lookup_order",
                "path": "$.refund_window",
                "value": False,
            }
        ],
    }
    trace_detail = {
        "trace": {"duration_ms": 1000, "status": "ok"},
        "tool_calls": [
            {
                "tool_name": "lookup_order",
                "arguments": {"order_id": "A-10045"},
                "result": {"refund_window": True},
            }
        ],
    }

    result = score_case(case, trace_detail, MockJudgeProvider())

    assert result["passed"] is False
    assert result["scores"]["tool_result_usage"] == 0.0


def test_jsonpath_get_supports_nested_arrays() -> None:
    assert jsonpath_get({"items": [{"name": "first"}]}, "$.items[0].name") == "first"
