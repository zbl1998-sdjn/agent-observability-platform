from fastapi import Header, HTTPException, status

from agentops_api.core.config import get_settings


def require_project_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> str:
    if not x_api_key or x_api_key != get_settings().demo_project_api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")
    return "demo-project"
