from datetime import datetime
from hashlib import sha256
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from agentops_api.api.deps import ProjectAuth, require_project_scope
from agentops_api.db.models import IdempotencyRecord
from agentops_api.db.session import get_db
from agentops_api.schemas.ingestion import TraceBatchIn, TraceBatchOut
from agentops_api.schemas.traces import TraceDetailOut, TraceListOut
from agentops_api.services.audit import record_audit_event
from agentops_api.services.ingestion import IngestionService
from agentops_api.services.trace_queries import (
    InvalidCursorError,
    QueryWindowTooLargeError,
    TraceFilters,
    TraceQueryService,
)

router = APIRouter(prefix="/v1/traces", tags=["traces"])

TraceReadAuth = Annotated[ProjectAuth, Depends(require_project_scope("traces:read"))]
TraceWriteAuth = Annotated[ProjectAuth, Depends(require_project_scope("traces:write"))]
DbSession = Annotated[Session, Depends(get_db)]
LimitQuery = Annotated[int, Query(ge=1, le=200)]
StartedFromQuery = Annotated[datetime | None, Query(alias="from")]
StartedToQuery = Annotated[datetime | None, Query(alias="to")]
StatusQuery = Annotated[list[str] | None, Query(alias="status")]
IdempotencyHeader = Annotated[str | None, Header(alias="Idempotency-Key")]


@router.post("/batch", status_code=status.HTTP_202_ACCEPTED, response_model=TraceBatchOut)
def ingest_trace_batch(
    batch: TraceBatchIn,
    auth: TraceWriteAuth,
    db: DbSession,
    idempotency_key: IdempotencyHeader = None,
) -> TraceBatchOut:
    request_hash = sha256(batch.model_dump_json().encode("utf-8")).hexdigest()
    if idempotency_key:
        existing = db.scalars(
            select(IdempotencyRecord).where(
                IdempotencyRecord.project_id == auth.project_id,
                IdempotencyRecord.endpoint == "POST /v1/traces/batch",
                IdempotencyRecord.idempotency_key == idempotency_key,
            )
        ).first()
        if existing is not None:
            if existing.request_hash != request_hash:
                raise HTTPException(status_code=409, detail="Idempotency key payload mismatch")
            return TraceBatchOut.model_validate(existing.response_body)
        db.rollback()
    result = IngestionService(db).ingest_batch(auth.project_id, batch)
    if idempotency_key:
        db.add(
            IdempotencyRecord(
                project_id=auth.project_id,
                endpoint="POST /v1/traces/batch",
                idempotency_key=idempotency_key,
                request_hash=request_hash,
                response_body=result.model_dump(mode="json"),
            )
        )
        db.commit()
    return result


@router.get("", response_model=TraceListOut)
def list_traces(
    auth: TraceReadAuth,
    db: DbSession,
    request: Request,
    limit: LimitQuery = 50,
    cursor: str | None = None,
    started_from: StartedFromQuery = None,
    started_to: StartedToQuery = None,
    status_filter: StatusQuery = None,
    model: str | None = None,
    tool_name: str | None = None,
    session_id: str | None = None,
) -> TraceListOut:
    filters = TraceFilters(
        limit=limit,
        cursor=cursor,
        started_from=started_from,
        started_to=started_to,
        status=status_filter,
        model=model,
        tool_name=tool_name,
        session_id=session_id,
    )
    try:
        result = TraceQueryService(db).list_traces(auth.project_id, filters)
    except InvalidCursorError as exc:
        raise HTTPException(status_code=400, detail="Invalid cursor") from exc
    except QueryWindowTooLargeError as exc:
        raise HTTPException(status_code=400, detail="Trace query time range too large") from exc
    record_audit_event(
        db,
        auth,
        "trace.list",
        resource_type="trace",
        details={
            "limit": filters.limit,
            "has_cursor": filters.cursor is not None,
            "status": filters.status,
            "model": filters.model,
            "tool_name": filters.tool_name,
            "session_id": filters.session_id,
            "result_count": len(result["items"]),
        },
        request=request,
        commit=True,
    )
    return TraceListOut(**result)


@router.get("/{trace_id}", response_model=TraceDetailOut)
def get_trace_detail(
    trace_id: str,
    auth: TraceReadAuth,
    db: DbSession,
    request: Request,
) -> TraceDetailOut:
    detail = TraceQueryService(db).get_trace_detail(auth.project_id, trace_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Trace not found")
    record_audit_event(
        db,
        auth,
        "trace.read",
        resource_type="trace",
        resource_id=trace_id,
        request=request,
        commit=True,
    )
    return TraceDetailOut(**detail)
