from datetime import UTC, datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from agentops_api.core.config import get_settings
from agentops_api.db.models import IdempotencyRecord, Trace


class RetentionService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def purge_expired_traces(self, *, now: datetime | None = None) -> int:
        retention_days = get_settings().trace_retention_days
        if retention_days <= 0:
            return 0

        reference_time = now or datetime.now(UTC)
        cutoff = reference_time - timedelta(days=retention_days)
        result = self.db.execute(delete(Trace).where(Trace.started_at < cutoff))
        return int(result.rowcount or 0)

    def purge_expired_idempotency_records(self, *, now: datetime | None = None) -> int:
        retention_hours = get_settings().idempotency_retention_hours
        if retention_hours <= 0:
            return 0

        reference_time = now or datetime.now(UTC)
        cutoff = reference_time - timedelta(hours=retention_hours)
        result = self.db.execute(
            delete(IdempotencyRecord).where(IdempotencyRecord.created_at < cutoff)
        )
        return int(result.rowcount or 0)
