from fastapi import APIRouter, Depends, Header, HTTPException, status

from agentops_api.api.deps import require_project_api_key
from agentops_api.schemas.ingestion import TraceBatchIn, TraceBatchOut
from agentops_api.schemas.traces import TraceDetailOut, TraceListOut
from agentops_api.services.demo_data import get_demo_trace_detail, get_demo_traces
from agentops_api.services.ingestion import IngestionService

router = APIRouter(prefix="/v1/traces", tags=["traces"])


@router.post("/batch", status_code=status.HTTP_202_ACCEPTED, response_model=TraceBatchOut)
def ingest_trace_batch(
    batch: TraceBatchIn,
    project_id: str = Depends(require_project_api_key),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> TraceBatchOut:
    _ = idempotency_key
    return IngestionService().ingest_batch(project_id, batch)


@router.get("", response_model=TraceListOut)
def list_traces() -> TraceListOut:
    return TraceListOut(items=get_demo_traces())


@router.get("/{trace_id}", response_model=TraceDetailOut)
def get_trace_detail(trace_id: str) -> TraceDetailOut:
    detail = get_demo_trace_detail(trace_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Trace not found")
    return TraceDetailOut(**detail)
