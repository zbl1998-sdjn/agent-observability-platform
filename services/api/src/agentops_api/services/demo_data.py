DEFAULT_DEMO_MODEL = "deepseek-v4-flash"

DEMO_TRACES = [
    {
        "id": "trace_demo_001",
        "external_id": "trace_demo_001",
        "name": "Refund assistant MCP run",
        "status": "error",
        "started_at": "2026-05-05T06:20:00Z",
        "ended_at": "2026-05-05T06:20:07Z",
        "duration_ms": 7020,
        "total_tokens": 1840,
        "total_cost": 0.0184,
        "model": DEFAULT_DEMO_MODEL,
        "tool_count": 3,
        "error_reason": "tool_result_usage failed",
    },
    {
        "id": "trace_demo_002",
        "external_id": "trace_demo_002",
        "name": "Calendar planning LangGraph run",
        "status": "ok",
        "started_at": "2026-05-05T06:24:00Z",
        "ended_at": "2026-05-05T06:24:04Z",
        "duration_ms": 4200,
        "total_tokens": 1220,
        "total_cost": 0.0122,
        "model": DEFAULT_DEMO_MODEL,
        "tool_count": 2,
        "error_reason": None,
    },
    {
        "id": "trace_demo_003",
        "external_id": "trace_demo_003",
        "name": "Knowledge search function call",
        "status": "ok",
        "started_at": "2026-05-05T06:29:00Z",
        "ended_at": "2026-05-05T06:29:03Z",
        "duration_ms": 3180,
        "total_tokens": 980,
        "total_cost": 0.0098,
        "model": DEFAULT_DEMO_MODEL,
        "tool_count": 1,
        "error_reason": None,
    },
]

DEMO_SPANS = {
    "trace_demo_001": [
        {
            "id": "span_001",
            "parent_id": None,
            "span_type": "model",
            "name": "plan refund response",
            "status": "ok",
            "duration_ms": 1180,
            "started_at": "2026-05-05T06:20:00Z",
        },
        {
            "id": "span_002",
            "parent_id": "span_001",
            "span_type": "tool",
            "name": "lookup_order",
            "status": "ok",
            "duration_ms": 820,
            "started_at": "2026-05-05T06:20:01Z",
        },
        {
            "id": "span_003",
            "parent_id": "span_001",
            "span_type": "mcp",
            "name": "orders.read",
            "status": "ok",
            "duration_ms": 290,
            "started_at": "2026-05-05T06:20:02Z",
        },
        {
            "id": "span_004",
            "parent_id": "span_001",
            "span_type": "model",
            "name": "final answer",
            "status": "error",
            "duration_ms": 4730,
            "started_at": "2026-05-05T06:20:03Z",
            "error": {
                "type": "EvaluationMismatch",
                "message": "Model ignored refund_window=false from lookup_order result.",
                "stack": "EvaluationMismatch: tool_result_usage failed",
            },
        },
    ],
    "trace_demo_002": [
        {
            "id": "span_010",
            "parent_id": None,
            "span_type": "langgraph",
            "name": "planner node",
            "status": "ok",
            "duration_ms": 1560,
            "started_at": "2026-05-05T06:24:00Z",
        },
        {
            "id": "span_011",
            "parent_id": "span_010",
            "span_type": "tool",
            "name": "calendar_free_busy",
            "status": "ok",
            "duration_ms": 640,
            "started_at": "2026-05-05T06:24:02Z",
        },
    ],
    "trace_demo_003": [
        {
            "id": "span_020",
            "parent_id": None,
            "span_type": "model",
            "name": "search answer",
            "status": "ok",
            "duration_ms": 3180,
            "started_at": "2026-05-05T06:29:00Z",
        }
    ],
}

DEMO_TOOL_CALLS = {
    "trace_demo_001": [
        {
            "span_id": "span_002",
            "provider": "openai",
            "tool_name": "lookup_order",
            "arguments": {"order_id": "A-10045"},
            "result": {"status": "delivered", "refund_window": False},
            "validation_status": "valid",
        }
    ],
    "trace_demo_002": [
        {
            "span_id": "span_011",
            "provider": "openai",
            "tool_name": "calendar_free_busy",
            "arguments": {"participant": "lee@example.com"},
            "result": {"free_slots": ["2026-05-06T09:00:00Z"]},
            "validation_status": "valid",
        }
    ],
    "trace_demo_003": [
        {
            "span_id": "span_020",
            "provider": "openai",
            "tool_name": "knowledge_search",
            "arguments": {"query": "MCP tracing"},
            "result": {"documents": 4},
            "validation_status": "valid",
        }
    ],
}

DEMO_MCP_MESSAGES = {
    "trace_demo_001": [
        {
            "span_id": "span_003",
            "server_name": "orders-mcp",
            "method": "orders.read",
            "request": {"order_id": "A-10045"},
            "response": {"status": "delivered", "refund_window": False},
            "protocol_error": None,
        }
    ]
}


def get_demo_traces() -> list[dict]:
    return DEMO_TRACES


def get_demo_trace(trace_id: str) -> dict | None:
    return next((trace for trace in DEMO_TRACES if trace["id"] == trace_id), None)


def get_demo_trace_detail(trace_id: str) -> dict | None:
    trace = get_demo_trace(trace_id)
    if trace is None:
        return None
    return {
        "trace": trace,
        "spans": DEMO_SPANS.get(trace_id, []),
        "tool_calls": DEMO_TOOL_CALLS.get(trace_id, []),
        "mcp_messages": DEMO_MCP_MESSAGES.get(trace_id, []),
    }
