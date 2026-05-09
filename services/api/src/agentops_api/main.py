from urllib.parse import urlparse

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from agentops_api.api import build_router
from agentops_api.core.config import get_settings
from agentops_api.core.middleware import RequestBodySizeLimitMiddleware

DEVELOPMENT_API_KEY_HASH_PEPPER = "agentops-development-pepper-change-me"


def _uses_default_database_credentials(database_url: str) -> bool:
    parsed = urlparse(database_url)
    return (parsed.username, parsed.password) == ("agentops", "agentops")


def create_app() -> FastAPI:
    settings = get_settings()
    if settings.deployment_environment == "production" and not settings.redaction_enabled:
        raise RuntimeError("REDACTION_ENABLED=false is not allowed in production")
    if (
        settings.deployment_environment == "production"
        and settings.eval_execution_backend != "durable_queue"
    ):
        raise RuntimeError("durable_queue eval execution is required in production")
    if settings.deployment_environment == "production" and settings.eval_script_targets_enabled:
        raise RuntimeError("eval script targets are not allowed in production")
    if (
        settings.deployment_environment == "production"
        and settings.api_key_hash_pepper == DEVELOPMENT_API_KEY_HASH_PEPPER
    ):
        raise RuntimeError("API_KEY_HASH_PEPPER must be rotated in production")
    if (
        settings.deployment_environment == "production"
        and _uses_default_database_credentials(settings.database_url)
    ):
        raise RuntimeError("default database credentials are not allowed in production")
    app = FastAPI(title="AgentOps Observability API", version="0.1.0")
    app.add_middleware(RequestBodySizeLimitMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(build_router())
    return app


app = create_app()
