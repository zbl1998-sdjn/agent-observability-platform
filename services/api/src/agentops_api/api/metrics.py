from fastapi import APIRouter

from agentops_api.services.demo_data import get_demo_traces

router = APIRouter(prefix="/v1/metrics", tags=["metrics"])


@router.get("/summary")
def metrics_summary() -> dict:
    traces = get_demo_traces()
    trace_count = len(traces)
    error_count = sum(1 for trace in traces if trace["status"] != "ok")
    total_cost = sum(float(trace["total_cost"]) for trace in traces)
    avg_duration_ms = int(sum(int(trace["duration_ms"]) for trace in traces) / trace_count)
    return {
        "trace_count": trace_count,
        "error_rate": round(error_count / trace_count, 4),
        "total_cost": round(total_cost, 6),
        "avg_duration_ms": avg_duration_ms,
        "total_tokens": sum(int(trace["total_tokens"]) for trace in traces),
    }
