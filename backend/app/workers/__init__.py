"""Background worker package for resumable course processing jobs."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.workers.job_worker import (
        WorkerConfig,
        process_next_queued_job,
        recover_stale_jobs,
        run_job,
        run_worker_loop,
    )

__all__ = [
    "WorkerConfig",
    "process_next_queued_job",
    "recover_stale_jobs",
    "run_job",
    "run_worker_loop",
]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from app.workers import job_worker

        return getattr(job_worker, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
