from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from secrets import compare_digest
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from agentops_api.core.security import hash_api_key, legacy_hash_api_key
from agentops_api.db.models import ApiKey
from agentops_api.db.session import get_db

ApiKeyHeader = Annotated[str | None, Header(alias="X-API-Key")]
DbSession = Annotated[Session, Depends(get_db)]


@dataclass(frozen=True)
class ProjectAuth:
    project_id: str
    api_key_id: str
    scopes: dict


def _has_scopes(scopes: dict, required_scopes: Iterable[str]) -> bool:
    if scopes.get("admin") is True:
        return True
    return all(scopes.get(scope) is True for scope in required_scopes)


def _authenticate_api_key(
    x_api_key: str | None,
    db: Session,
    required_scopes: Iterable[str],
) -> ProjectAuth:
    if not x_api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")

    key_hash = hash_api_key(x_api_key)
    legacy_key_hash = legacy_hash_api_key(x_api_key)
    api_key = db.scalars(
        select(ApiKey).where(
            ApiKey.key_hash.in_([key_hash, legacy_key_hash]),
            ApiKey.revoked_at.is_(None),
        )
    ).first()
    if api_key is None or not (
        compare_digest(api_key.key_hash, key_hash)
        or compare_digest(api_key.key_hash, legacy_key_hash)
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")
    if not _has_scopes(api_key.scopes or {}, required_scopes):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="API key scope denied")

    api_key.last_used_at = datetime.now(UTC)
    if compare_digest(api_key.key_hash, legacy_key_hash):
        api_key.key_hash = key_hash
    db.commit()
    return ProjectAuth(
        project_id=api_key.project_id,
        api_key_id=api_key.id,
        scopes=api_key.scopes or {},
    )


def require_project_api_key(
    db: DbSession,
    x_api_key: ApiKeyHeader = None,
) -> ProjectAuth:
    return _authenticate_api_key(x_api_key, db, ())


def require_project_scope(scope: str):
    def dependency(
        db: DbSession,
        x_api_key: ApiKeyHeader = None,
    ) -> ProjectAuth:
        return _authenticate_api_key(x_api_key, db, (scope,))

    return dependency
