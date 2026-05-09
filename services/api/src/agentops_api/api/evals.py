from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agentops_api.api.deps import ProjectAuth, require_project_scope
from agentops_api.core.config import get_settings
from agentops_api.db.models import EvalCase, EvalDataset, EvalResult, EvalRun
from agentops_api.db.session import get_db
from agentops_api.schemas.evals import (
    EvalCaseCreate,
    EvalCaseUpdate,
    EvalDatasetCreate,
    EvalDatasetImport,
    EvalDatasetUpdate,
    EvalRunCreate,
)
from agentops_api.services.audit import record_audit_event
from agentops_api.services.eval_data import build_demo_eval_report
from agentops_api.services.eval_queue import EvalQueueService

datasets_router = APIRouter(prefix="/v1/eval-datasets", tags=["evaluations"])
eval_runs_router = APIRouter(prefix="/v1/eval-runs", tags=["evaluations"])

EvalReadAuth = Annotated[ProjectAuth, Depends(require_project_scope("evals:read"))]
EvalWriteAuth = Annotated[ProjectAuth, Depends(require_project_scope("evals:write"))]
DbSession = Annotated[Session, Depends(get_db)]


@datasets_router.get("")
def get_eval_datasets(auth: EvalReadAuth, db: DbSession) -> dict:
    case_counts = dict(
        db.execute(
            select(EvalCase.dataset_id, func.count(EvalCase.id))
            .join(EvalDataset, EvalDataset.id == EvalCase.dataset_id)
            .where(EvalDataset.project_id == auth.project_id)
            .group_by(EvalCase.dataset_id)
        ).all()
    )
    datasets = db.scalars(
        select(EvalDataset)
        .where(EvalDataset.project_id == auth.project_id)
        .order_by(EvalDataset.created_at.desc())
    ).all()
    return {
        "items": [
            _serialize_dataset(dataset, case_count=case_counts.get(dataset.id, 0))
            for dataset in datasets
        ]
    }


@datasets_router.post("", status_code=status.HTTP_201_CREATED)
def create_eval_dataset(
    payload: EvalDatasetCreate,
    auth: EvalWriteAuth,
    db: DbSession,
) -> dict:
    dataset = EvalDataset(
        project_id=auth.project_id,
        name=payload.name,
        version=payload.version,
        dataset_metadata=payload.metadata,
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    return _serialize_dataset_detail(dataset, [])


@datasets_router.get("/{dataset_id}")
def get_eval_dataset(dataset_id: str, auth: EvalReadAuth, db: DbSession) -> dict:
    dataset = _get_dataset_or_404(db, auth.project_id, dataset_id)
    cases = db.scalars(
        select(EvalCase).where(EvalCase.dataset_id == dataset.id).order_by(EvalCase.created_at)
    ).all()
    return _serialize_dataset_detail(dataset, cases)


@datasets_router.patch("/{dataset_id}")
def update_eval_dataset(
    dataset_id: str,
    payload: EvalDatasetUpdate,
    auth: EvalWriteAuth,
    db: DbSession,
) -> dict:
    dataset = _get_dataset_or_404(db, auth.project_id, dataset_id)
    if payload.name is not None:
        dataset.name = payload.name
    if payload.version is not None:
        dataset.version = payload.version
    if payload.metadata is not None:
        dataset.dataset_metadata = payload.metadata
    db.commit()
    db.refresh(dataset)
    cases = db.scalars(select(EvalCase).where(EvalCase.dataset_id == dataset.id)).all()
    return _serialize_dataset_detail(dataset, cases)


@datasets_router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_eval_dataset(dataset_id: str, auth: EvalWriteAuth, db: DbSession) -> Response:
    dataset = _get_dataset_or_404(db, auth.project_id, dataset_id)
    db.delete(dataset)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@datasets_router.post("/{dataset_id}/cases", status_code=status.HTTP_201_CREATED)
def create_eval_case(
    dataset_id: str,
    payload: EvalCaseCreate,
    auth: EvalWriteAuth,
    db: DbSession,
) -> dict:
    dataset = _get_dataset_or_404(db, auth.project_id, dataset_id)
    case = EvalCase(dataset_id=dataset.id, **payload.model_dump())
    db.add(case)
    db.commit()
    db.refresh(case)
    return _serialize_case(case)


@datasets_router.patch("/cases/{case_id}")
def update_eval_case(
    case_id: str,
    payload: EvalCaseUpdate,
    auth: EvalWriteAuth,
    db: DbSession,
) -> dict:
    case = _get_case_or_404(db, auth.project_id, case_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(case, key, value)
    db.commit()
    db.refresh(case)
    return _serialize_case(case)


@datasets_router.delete("/cases/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_eval_case(case_id: str, auth: EvalWriteAuth, db: DbSession) -> Response:
    case = _get_case_or_404(db, auth.project_id, case_id)
    db.delete(case)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@datasets_router.post("/import", status_code=status.HTTP_201_CREATED)
def import_eval_dataset(payload: EvalDatasetImport, auth: EvalWriteAuth, db: DbSession) -> dict:
    dataset = EvalDataset(
        project_id=auth.project_id,
        name=payload.dataset.name,
        version=payload.dataset.version,
        dataset_metadata=payload.dataset.metadata,
    )
    db.add(dataset)
    db.flush()
    cases = [EvalCase(dataset_id=dataset.id, **case.model_dump()) for case in payload.cases]
    db.add_all(cases)
    db.commit()
    db.refresh(dataset)
    return _serialize_dataset_detail(dataset, cases)


@datasets_router.get("/{dataset_id}/export")
def export_eval_dataset(
    dataset_id: str,
    auth: EvalReadAuth,
    db: DbSession,
    request: Request,
) -> dict:
    dataset = _get_dataset_or_404(db, auth.project_id, dataset_id)
    cases = db.scalars(
        select(EvalCase).where(EvalCase.dataset_id == dataset.id).order_by(EvalCase.created_at)
    ).all()
    record_audit_event(
        db,
        auth,
        "eval_dataset.export",
        resource_type="eval_dataset",
        resource_id=dataset.id,
        details={"case_count": len(cases)},
        request=request,
        commit=True,
    )
    return {
        "dataset": {
            "name": dataset.name,
            "version": dataset.version,
            "metadata": dataset.dataset_metadata,
        },
        "cases": [_serialize_case_payload(case) for case in cases],
    }


@eval_runs_router.post("", status_code=status.HTTP_202_ACCEPTED)
def create_eval_run(
    payload: EvalRunCreate,
    auth: EvalWriteAuth,
    db: DbSession,
) -> dict:
    try:
        run = EvalQueueService(db).create_run_and_enqueue(auth.project_id, payload)
    except ValueError as exc:
        status_code = 404 if str(exc) == "Eval dataset not found" else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
    return _serialize_eval_run(db, run)


@eval_runs_router.get("")
def list_eval_runs(auth: EvalReadAuth, db: DbSession) -> dict:
    runs = db.scalars(
        select(EvalRun)
        .where(EvalRun.project_id == auth.project_id)
        .order_by(EvalRun.created_at.desc(), EvalRun.id.desc())
    ).all()
    return {"items": [_serialize_eval_run_summary(run) for run in runs]}


@eval_runs_router.get("/{eval_run_id}")
def get_eval_run(eval_run_id: str, auth: EvalReadAuth, db: DbSession) -> dict:
    if _is_uuid(eval_run_id):
        run = db.get(EvalRun, eval_run_id)
        if run is not None and run.project_id == auth.project_id:
            return _serialize_eval_run(db, run)
    if not get_settings().demo_eval_report_enabled:
        raise HTTPException(status_code=404, detail="Eval run not found")
    report = build_demo_eval_report(eval_run_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Eval run not found")
    return report


@eval_runs_router.post("/{eval_run_id}/cancel")
def cancel_eval_run(eval_run_id: str, auth: EvalWriteAuth, db: DbSession) -> dict:
    try:
        run = EvalQueueService(db).cancel_run(auth.project_id, eval_run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _serialize_eval_run(db, run)


def _get_dataset_or_404(db: Session, project_id: str, dataset_id: str) -> EvalDataset:
    dataset = db.get(EvalDataset, dataset_id)
    if dataset is None or dataset.project_id != project_id:
        raise HTTPException(status_code=404, detail="Eval dataset not found")
    return dataset


def _get_case_or_404(db: Session, project_id: str, case_id: str) -> EvalCase:
    case = db.scalars(
        select(EvalCase)
        .join(EvalDataset, EvalDataset.id == EvalCase.dataset_id)
        .where(EvalCase.id == case_id, EvalDataset.project_id == project_id)
    ).first()
    if case is None:
        raise HTTPException(status_code=404, detail="Eval case not found")
    return case


def _serialize_dataset(dataset: EvalDataset, case_count: int) -> dict:
    return {
        "id": dataset.id,
        "name": dataset.name,
        "version": dataset.version,
        "case_count": case_count,
        "metadata": dataset.dataset_metadata,
    }


def _serialize_dataset_detail(dataset: EvalDataset, cases: list[EvalCase]) -> dict:
    return {
        **_serialize_dataset(dataset, len(cases)),
        "cases": [_serialize_case(case) for case in cases],
    }


def _serialize_case(case: EvalCase) -> dict:
    return {
        "id": case.id,
        "dataset_id": case.dataset_id,
        **_serialize_case_payload(case),
    }


def _serialize_case_payload(case: EvalCase) -> dict:
    return {
        "name": case.name,
        "input": case.input,
        "expected_tools": case.expected_tools,
        "expected_arguments": case.expected_arguments,
        "assertions": case.assertions,
    }


def _serialize_eval_run(db: Session, run: EvalRun) -> dict:
    results = db.scalars(
        select(EvalResult)
        .where(EvalResult.eval_run_id == run.id)
        .order_by(EvalResult.created_at, EvalResult.id)
    ).all()
    cases = {
        case.id: case
        for case in db.scalars(
            select(EvalCase).where(EvalCase.id.in_([result.eval_case_id for result in results]))
        ).all()
    }
    dataset = db.get(EvalDataset, run.dataset_id)
    return {
        "id": run.id,
        "dataset_id": run.dataset_id,
        "dataset_name": dataset.name if dataset else "",
        "judge_provider": run.judge_provider,
        "judge_version": run.judge_version,
        "status": run.status,
        "pass_rate": float(run.pass_rate),
        "score_summary": run.score_summary,
        "run_metadata": run.run_metadata,
        "results": [
            _serialize_eval_result(result, cases.get(result.eval_case_id)) for result in results
        ],
    }


def _serialize_eval_run_summary(run: EvalRun) -> dict:
    return {
        "id": run.id,
        "dataset_id": run.dataset_id,
        "judge_provider": run.judge_provider,
        "judge_version": run.judge_version,
        "status": run.status,
        "pass_rate": float(run.pass_rate),
        "score_summary": run.score_summary,
        "created_at": run.created_at.isoformat() if run.created_at else None,
    }


def _serialize_eval_result(result: EvalResult, case: EvalCase | None) -> dict:
    return {
        "case_id": result.eval_case_id,
        "case_name": case.name if case else "",
        "trace_id": (
            result.output.get("trace_id")
            or result.output.get("trace_external_id")
            or result.trace_id
        ),
        "passed": not result.failures,
        "scores": result.scores,
        "total_score": _total_score(result.scores),
        "failures": result.failures,
        "explanation": result.explanation,
        "output": result.output,
    }


def _total_score(scores: dict) -> float:
    values = [float(value) for key, value in scores.items() if key != "latency_ms"]
    return round(sum(values) / len(values), 4) if values else 0.0


def _is_uuid(value: str) -> bool:
    try:
        UUID(value)
    except ValueError:
        return False
    return True
