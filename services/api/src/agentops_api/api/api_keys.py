from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from agentops_api.api.deps import ProjectAuth, require_project_scope
from agentops_api.core.security import api_key_prefix, generate_api_key, hash_api_key
from agentops_api.db.models import ApiKey
from agentops_api.db.session import get_db
from agentops_api.schemas.api_keys import ApiKeyCreate
from agentops_api.services.audit import record_audit_event

router = APIRouter(prefix="/v1/api-keys", tags=["api-keys"])

ApiKeyReadAuth = Annotated[ProjectAuth, Depends(require_project_scope("api_keys:read"))]
ApiKeyWriteAuth = Annotated[ProjectAuth, Depends(require_project_scope("api_keys:write"))]
DbSession = Annotated[Session, Depends(get_db)]


@router.get("")
def list_api_keys(auth: ApiKeyReadAuth, db: DbSession, request: Request) -> dict:
    keys = db.scalars(
        select(ApiKey)
        .where(ApiKey.project_id == auth.project_id)
        .order_by(ApiKey.created_at.desc(), ApiKey.id.desc())
    ).all()
    record_audit_event(
        db,
        auth,
        "api_key.list",
        resource_type="api_key",
        details={"count": len(keys)},
        request=request,
        commit=True,
    )
    return {"items": [_serialize_api_key(key) for key in keys]}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_api_key(
    payload: ApiKeyCreate,
    auth: ApiKeyWriteAuth,
    db: DbSession,
    request: Request,
) -> dict:
    plaintext = generate_api_key()
    api_key = ApiKey(
        project_id=auth.project_id,
        name=payload.name,
        key_hash=hash_api_key(plaintext),
        key_prefix=api_key_prefix(plaintext),
        scopes=payload.scopes,
    )
    db.add(api_key)
    db.flush()
    record_audit_event(
        db,
        auth,
        "api_key.create",
        resource_type="api_key",
        resource_id=api_key.id,
        details={"name": api_key.name, "scopes": api_key.scopes},
        request=request,
    )
    db.commit()
    db.refresh(api_key)
    return {**_serialize_api_key(api_key), "key": plaintext}


@router.post("/{api_key_id}/revoke")
def revoke_api_key(api_key_id: str, auth: ApiKeyWriteAuth, db: DbSession, request: Request) -> dict:
    api_key = db.get(ApiKey, api_key_id)
    if api_key is None or api_key.project_id != auth.project_id:
        raise HTTPException(status_code=404, detail="API key not found")
    api_key.revoked_at = datetime.now(UTC)
    record_audit_event(
        db,
        auth,
        "api_key.revoke",
        resource_type="api_key",
        resource_id=api_key.id,
        details={"name": api_key.name},
        request=request,
    )
    db.commit()
    db.refresh(api_key)
    return _serialize_api_key(api_key)


def _serialize_api_key(api_key: ApiKey) -> dict:
    return {
        "id": api_key.id,
        "name": api_key.name,
        "key_prefix": api_key.key_prefix,
        "scopes": api_key.scopes,
        "revoked_at": api_key.revoked_at.isoformat() if api_key.revoked_at else None,
        "last_used_at": api_key.last_used_at.isoformat() if api_key.last_used_at else None,
        "created_at": api_key.created_at.isoformat() if api_key.created_at else None,
    }
