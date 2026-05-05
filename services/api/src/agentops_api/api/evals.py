from fastapi import APIRouter, HTTPException, status

from agentops_api.services.eval_data import build_demo_eval_report, list_eval_datasets

datasets_router = APIRouter(prefix="/v1/eval-datasets", tags=["evaluations"])
eval_runs_router = APIRouter(prefix="/v1/eval-runs", tags=["evaluations"])


@datasets_router.get("")
def get_eval_datasets() -> dict:
    return {"items": list_eval_datasets()}


@eval_runs_router.post("", status_code=status.HTTP_202_ACCEPTED)
def create_eval_run() -> dict:
    return {"id": "eval_run_demo_001", "status": "completed"}


@eval_runs_router.get("/{eval_run_id}")
def get_eval_run(eval_run_id: str) -> dict:
    report = build_demo_eval_report(eval_run_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Eval run not found")
    return report
