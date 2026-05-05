from fastapi import APIRouter, Depends, Header, status

from agentops_api.api.deps import require_project_api_key
from agentops_api.schemas.ingestion import TraceBatchIn, TraceBatchOut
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
