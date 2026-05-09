from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from agentops_api.api.deps import ProjectAuth
from agentops_api.db.models import AuditLog


def record_audit_event(
    db: Session,
    auth: ProjectAuth,
    action: str,
    *,
    resource_type: str | None = None,
    resource_id: str | None = None,
    details: dict[str, Any] | None = None,
    request: Request | None = None,
    commit: bool = False,
) -> AuditLog:
    audit_log = AuditLog(
        project_id=auth.project_id,
        api_key_id=auth.api_key_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=request.client.host if request and request.client else None,
        user_agent=request.headers.get("user-agent") if request else None,
        audit_metadata=details or {},
    )
    db.add(audit_log)
    if commit:
        db.commit()
    return audit_log
