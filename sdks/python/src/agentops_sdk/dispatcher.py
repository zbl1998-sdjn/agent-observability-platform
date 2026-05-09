from __future__ import annotations

import time
from collections.abc import Callable
from threading import Event, Thread

Batch = dict[str, list[dict]]


class BatchDispatcher:
    def __init__(
        self,
        drain_batch: Callable[[], Batch],
        send_batch: Callable[[Batch], None],
        requeue_batch: Callable[[Batch], None],
        has_data: Callable[[], bool],
        flush_interval_seconds: float,
        max_retries: int,
        retry_backoff_seconds: float,
    ) -> None:
        self._drain_batch = drain_batch
        self._send_batch = send_batch
        self._requeue_batch = requeue_batch
        self._has_data = has_data
        self._flush_interval_seconds = flush_interval_seconds
        self._max_retries = max_retries
        self._retry_backoff_seconds = retry_backoff_seconds
        self._wake = Event()
        self._stop = Event()
        self._thread = Thread(target=self._run, name="agentops-sdk-flush", daemon=True)
        self.last_error: Exception | None = None

    def start(self) -> None:
        self._thread.start()

    def notify(self) -> None:
        self._wake.set()

    def close(self) -> None:
        self._stop.set()
        self._wake.set()
        self._thread.join(timeout=max(self._flush_interval_seconds, 1.0))
        self.flush_now(raise_on_error=True)

    def flush_now(self, raise_on_error: bool) -> None:
        payload = self._drain_batch()
        if not _has_payload(payload):
            return
        try:
            self._send_with_retries(payload)
            self.last_error = None
        except Exception as exc:
            self.last_error = exc
            self._requeue_batch(payload)
            if raise_on_error:
                raise

    def _run(self) -> None:
        while not self._stop.is_set():
            self._wake.wait(self._flush_interval_seconds)
            self._wake.clear()
            if self._has_data():
                self.flush_now(raise_on_error=False)

    def _send_with_retries(self, payload: Batch) -> None:
        for attempt in range(self._max_retries + 1):
            try:
                self._send_batch(payload)
                return
            except Exception:
                if attempt >= self._max_retries:
                    raise
                time.sleep(self._retry_backoff_seconds * (2**attempt))


def _has_payload(payload: Batch) -> bool:
    return any(payload.values())
