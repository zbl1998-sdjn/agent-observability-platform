from agentops_api.db import models
from agentops_api.db.base import Base


def test_metadata_contains_core_tables() -> None:
    assert models.Team.__tablename__ == "teams"
    assert {
        "teams",
        "projects",
        "api_keys",
        "traces",
        "spans",
        "tool_calls",
        "mcp_messages",
        "eval_datasets",
        "eval_cases",
        "eval_runs",
        "eval_results",
    }.issubset(Base.metadata.tables.keys())


def test_span_has_trace_and_parent_relationships() -> None:
    span_columns = Base.metadata.tables["spans"].columns

    assert "trace_id" in span_columns
    assert "parent_span_id" in span_columns
    assert "span_type" in span_columns
