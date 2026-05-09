from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from agentops_api.core.config import get_settings
from agentops_api.db.models import EvalJob, EvalRun
from agentops_api.schemas.evals import EvalRunCreate
from agentops_api.services.eval_runner import OfflineReplayRunner


class EvalQueueService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_run_and_enqueue(self, project_id: str, request: EvalRunCreate) -> EvalRun:
        run = OfflineReplayRunner(self.db).create_run(project_id, request)
        job = EvalJob(
            project_id=project_id,
            eval_run_id=run.id,
            status="queued",
            job_payload=request.model_dump(mode="json"),
            max_attempts=get_settings().eval_job_max_attempts,
            timeout_seconds=get_settings().eval_job_timeout_seconds,
            available_at=datetime.now(UTC),
        )
        self.db.add(job)
        self.db.commit()
        self.db.refresh(run)
        return run

    def cancel_run(self, project_id: str, run_id: str) -> EvalRun:
        run = self.db.get(EvalRun, run_id)
        if run is None or run.project_id != project_id:
            raise ValueError("Eval run not found")
        if run.status in {"completed", "failed", "cancelled"}:
            return run

        job = self.db.scalars(select(EvalJob).where(EvalJob.eval_run_id == run.id)).first()
        now = datetime.now(UTC)
        if job is not None:
            job.cancel_requested_at = now
            if job.status == "queued":
                job.status = "cancelled"
                job.finished_at = now
        run.status = "cancelled"
        run.ended_at = now
        run.score_summary = {**(run.score_summary or {}), "cancelled": True}
        self.db.commit()
        self.db.refresh(run)
        return run

    def process_next_job(self, worker_id: str | None = None) -> EvalJob | None:
        self.recover_stale_jobs()
        job = self._claim_next_job(worker_id or f"worker-{uuid4()}")
        if job is None:
            return None
        return self._execute_claimed_job(job)

    def recover_stale_jobs(self) -> int:
        cutoff = datetime.now(UTC) - timedelta(seconds=get_settings().eval_job_stale_after_seconds)
        stale_jobs = self.db.scalars(
            select(EvalJob).where(EvalJob.status == "running", EvalJob.locked_at < cutoff)
        ).all()
        recovered = 0
        for job in stale_jobs:
            if job.attempts >= job.max_attempts:
                self._mark_job_failed(job, "Eval job exceeded timeout while running")
            else:
                self._requeue_job(job, "Eval job lock expired")
            recovered += 1
        if recovered:
            self.db.commit()
        return recovered

    def _claim_next_job(self, worker_id: str) -> EvalJob | None:
        now = datetime.now(UTC)
        claim_statement = (
            select(EvalJob)
            .where(
                EvalJob.status == "queued",
                EvalJob.available_at <= now,
                or_(EvalJob.cancel_requested_at.is_(None), EvalJob.cancel_requested_at > now),
            )
            .order_by(EvalJob.created_at, EvalJob.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        job = self.db.scalars(claim_statement).first()
        if job is None:
            self.db.rollback()
            return None
        job.status = "running"
        job.locked_at = now
        job.locked_by = worker_id
        job.started_at = job.started_at or now
        job.attempts += 1
        run = self.db.get(EvalRun, job.eval_run_id)
        if run is not None and run.status != "cancelled":
            run.status = "running"
            run.started_at = run.started_at or now
        self.db.commit()
        self.db.refresh(job)
        return job

    def _execute_claimed_job(self, job: EvalJob) -> EvalJob:
        if job.cancel_requested_at is not None:
            self._mark_job_cancelled(job)
            self.db.commit()
            return job

        request = EvalRunCreate.model_validate(job.job_payload)
        deadline = datetime.now(UTC) + timedelta(seconds=job.timeout_seconds)
        try:
            OfflineReplayRunner(self.db).execute_run(
                job.project_id,
                job.eval_run_id,
                request,
                deadline,
                lambda: self._cancel_requested(job.id),
            )
        except Exception as exc:
            self.db.rollback()
            job = self.db.get(EvalJob, job.id)
            if job is None:
                raise
            if job.attempts < job.max_attempts and job.cancel_requested_at is None:
                self._requeue_job(job, str(exc))
            else:
                self._mark_job_failed(job, str(exc))
            self.db.commit()
            return job

        job = self.db.get(EvalJob, job.id)
        if job is None:
            raise ValueError("Eval job disappeared during execution")
        run = self.db.get(EvalRun, job.eval_run_id)
        if run is not None and run.status == "cancelled":
            self._mark_job_cancelled(job)
            self.db.commit()
            self.db.refresh(job)
            return job
        job.status = "completed"
        job.finished_at = datetime.now(UTC)
        job.locked_at = None
        job.locked_by = None
        job.last_error = None
        self.db.commit()
        self.db.refresh(job)
        return job

    def _cancel_requested(self, job_id: str) -> bool:
        job = self.db.get(EvalJob, job_id)
        if job is None:
            return True
        self.db.expire(job)
        return job.cancel_requested_at is not None

    def _requeue_job(self, job: EvalJob, message: str) -> None:
        now = datetime.now(UTC)
        job.status = "queued"
        job.available_at = now + timedelta(seconds=get_settings().eval_job_retry_delay_seconds)
        job.locked_at = None
        job.locked_by = None
        job.last_error = message
        run = self.db.get(EvalRun, job.eval_run_id)
        if run is not None:
            run.status = "queued"
            run.score_summary = {**(run.score_summary or {}), "last_error": message}

    def _mark_job_failed(self, job: EvalJob, message: str) -> None:
        now = datetime.now(UTC)
        job.status = "failed"
        job.finished_at = now
        job.locked_at = None
        job.locked_by = None
        job.last_error = message
        OfflineReplayRunner(self.db).fail_run(
            job.project_id,
            job.eval_run_id,
            message,
            commit=False,
        )

    def _mark_job_cancelled(self, job: EvalJob) -> None:
        now = datetime.now(UTC)
        job.status = "cancelled"
        job.finished_at = now
        job.locked_at = None
        job.locked_by = None
        run = self.db.get(EvalRun, job.eval_run_id)
        if run is not None:
            run.status = "cancelled"
            run.ended_at = now
            run.score_summary = {**(run.score_summary or {}), "cancelled": True}
