from fastapi import APIRouter

from agentops_api.api.api_keys import router as api_keys_router
from agentops_api.api.evals import datasets_router, eval_runs_router
from agentops_api.api.health import router as health_router
from agentops_api.api.metrics import router as metrics_router
from agentops_api.api.traces import router as traces_router


def build_router() -> APIRouter:
    router = APIRouter()
    router.include_router(health_router)
    router.include_router(traces_router)
    router.include_router(metrics_router)
    router.include_router(api_keys_router)
    router.include_router(datasets_router)
    router.include_router(eval_runs_router)
    return router
