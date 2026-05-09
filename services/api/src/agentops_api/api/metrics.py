from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from agentops_api.api.deps import ProjectAuth, require_project_scope
from agentops_api.db.session import get_db
from agentops_api.services.trace_queries import (
    QueryWindowTooLargeError,
    TraceFilters,
    TraceQueryService,
)

router = APIRouter(prefix="/v1/metrics", tags=["metrics"])

TraceReadAuth = Annotated[ProjectAuth, Depends(require_project_scope("traces:read"))]
DbSession = Annotated[Session, Depends(get_db)]
StartedFromQuery = Annotated[datetime | None, Query(alias="from")]
StartedToQuery = Annotated[datetime | None, Query(alias="to")]
StatusQuery = Annotated[list[str] | None, Query(alias="status")]


@router.get("/summary")
def metrics_summary(
    auth: TraceReadAuth,
    db: DbSession,
    started_from: StartedFromQuery = None,
    started_to: StartedToQuery = None,
    status_filter: StatusQuery = None,
    model: str | None = None,
    tool_name: str | None = None,
    session_id: str | None = None,
) -> dict:
    filters = TraceFilters(
        started_from=started_from,
        started_to=started_to,
        status=status_filter,
        model=model,
        tool_name=tool_name,
        session_id=session_id,
    )
    try:
        return TraceQueryService(db).metrics_summary(auth.project_id, filters)
    except QueryWindowTooLargeError as exc:
        raise HTTPException(status_code=400, detail="Trace query time range too large") from exc
