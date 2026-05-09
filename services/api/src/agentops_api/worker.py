import argparse
import logging
import signal
import time

from sqlalchemy import text

from agentops_api.core.config import get_settings
from agentops_api.db.session import SessionLocal
from agentops_api.services.eval_queue import EvalQueueService
from agentops_api.services.retention import RetentionService

logger = logging.getLogger("agentops_api.worker")


def check_database() -> None:
    with SessionLocal() as session:
        session.execute(text("SELECT 1"))


def run(
    interval_seconds: int,
    retention_interval_seconds: int,
    worker_id: str,
    max_eval_jobs_per_tick: int,
) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    should_stop = False
    next_retention_at = 0.0

    def request_stop(_signum: int, _frame: object) -> None:
        nonlocal should_stop
        should_stop = True

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    logger.info("worker started")

    while not should_stop:
        check_database()
        processed_jobs = process_eval_jobs(worker_id, max_eval_jobs_per_tick)
        if processed_jobs:
            logger.info("eval queue pass complete processed_jobs=%s", processed_jobs)
        now = time.monotonic()
        if now >= next_retention_at:
            purged_traces, purged_idempotency_records = purge_expired_data()
            logger.info(
                "retention pass complete purged_traces=%s purged_idempotency_records=%s",
                purged_traces,
                purged_idempotency_records,
            )
            next_retention_at = now + retention_interval_seconds
        time.sleep(interval_seconds)

    logger.info("worker stopped")


def main() -> None:
    parser = argparse.ArgumentParser(description="AgentOps background worker")
    parser.add_argument("--once", action="store_true", help="check dependencies once and exit")
    parser.add_argument("--retention-once", action="store_true", help="purge expired traces once")
    parser.add_argument("--eval-once", action="store_true", help="process queued eval jobs once")
    parser.add_argument("--worker-id", default="agentops-worker")
    parser.add_argument("--max-eval-jobs-per-tick", type=int, default=1)
    parser.add_argument("--interval-seconds", type=int, default=30)
    parser.add_argument(
        "--retention-interval-seconds",
        type=int,
        default=get_settings().worker_retention_interval_seconds,
    )
    args = parser.parse_args()

    if args.retention_once:
        purged_traces, purged_idempotency_records = purge_expired_data(commit=True)
        print(
            f"purged_traces={purged_traces} "
            f"purged_idempotency_records={purged_idempotency_records}"
        )
        return

    if args.eval_once:
        processed_jobs = process_eval_jobs(args.worker_id, args.max_eval_jobs_per_tick)
        print(f"processed_eval_jobs={processed_jobs}")
        return

    if args.once:
        check_database()
        return

    run(
        args.interval_seconds,
        args.retention_interval_seconds,
        args.worker_id,
        args.max_eval_jobs_per_tick,
    )


def process_eval_jobs(worker_id: str, max_jobs: int) -> int:
    processed = 0
    for _ in range(max(0, max_jobs)):
        with SessionLocal() as session:
            job = EvalQueueService(session).process_next_job(worker_id)
            if job is None:
                break
            processed += 1
    return processed


def purge_expired_data(*, commit: bool = True) -> tuple[int, int]:
    with SessionLocal() as session:
        retention = RetentionService(session)
        purged_traces = retention.purge_expired_traces()
        purged_idempotency_records = retention.purge_expired_idempotency_records()
        if commit:
            session.commit()
        return purged_traces, purged_idempotency_records


if __name__ == "__main__":
    main()
