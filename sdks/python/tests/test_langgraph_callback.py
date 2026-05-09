import pytest

from agentops_sdk import LangGraphCallbackHandler, TraceRecorder


def test_langgraph_callback_records_node_edge_state_and_tool_call() -> None:
    recorder = TraceRecorder()
    callback = LangGraphCallbackHandler(recorder, trace_external_id="trace_graph_001")

    with recorder.start_trace(name="graph", external_id="trace_graph_001"):
        callback.on_node_start("plan", {"step": 1}, run_id="node-1")
        callback.on_node_end("plan", {"step": 2}, run_id="node-1")
        callback.on_edge("plan", "lookup", {"route": "lookup"})
        callback.on_tool_start(
            "lookup_order",
            {"order_id": "A-10045"},
            run_id="tool-1",
            node="lookup",
        )
        callback.on_tool_end(
            "lookup_order",
            {"status": "delivered"},
            run_id="tool-1",
        )

    payload = recorder.to_batch()

    assert [span["span_type"] for span in payload["spans"]] == [
        "langgraph",
        "langgraph",
        "tool",
    ]
    assert payload["spans"][0]["attributes"] == {"node": "plan"}
    assert payload["spans"][0]["input"] == {"state": {"step": 1}}
    assert payload["spans"][0]["output"] == {"state": {"step": 2}}
    assert payload["spans"][1]["attributes"]["edge"] == "plan->lookup"
    assert payload["tool_calls"][0]["tool_name"] == "lookup_order"
    assert payload["tool_calls"][0]["arguments"] == {"order_id": "A-10045"}


def test_langgraph_callback_records_tool_error() -> None:
    recorder = TraceRecorder()
    callback = LangGraphCallbackHandler(recorder, trace_external_id="trace_graph_error")

    with recorder.start_trace(name="graph", external_id="trace_graph_error"):
        callback.on_tool_start("lookup_order", {"order_id": "A-10045"}, run_id="tool-1")
        callback.on_tool_error("lookup_order", RuntimeError("tool failed"), run_id="tool-1")

    payload = recorder.to_batch()

    assert payload["spans"][0]["status"] == "error"
    assert payload["tool_calls"][0]["validation_status"] == "error"


def test_langgraph_callback_rejects_unknown_span_end() -> None:
    callback = LangGraphCallbackHandler(TraceRecorder(), trace_external_id="trace_graph_missing")

    with pytest.raises(ValueError, match="No active LangGraph node span"):
        callback.on_node_end("missing")
