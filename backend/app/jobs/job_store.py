"""
SatQuery AI - Analysis Job Store
Thread-safe in-memory + SQLite store for tracking asynchronous analysis execution state and progress.
"""

import time
import uuid
import threading
from dataclasses import dataclass, field, asdict
from typing import Optional, Dict, Any

from backend.app.services.db_service import db_service


@dataclass
class AnalysisJob:
    job_id: str
    status: str  # 'queued', 'running', 'completed', 'failed'
    stage: str   # Current processing stage name
    progress_pct: int
    message: str
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    overlay_bytes: Optional[bytes] = None
    report_bytes: Optional[bytes] = None

    def model_dump(self) -> Dict[str, Any]:
        d = asdict(self)
        d.pop("overlay_bytes", None)
        d.pop("report_bytes", None)
        return d

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump()


class JobStore:
    def __init__(self, max_jobs: int = 200):
        self._jobs: Dict[str, AnalysisJob] = {}
        self._lock = threading.Lock()
        self._max_jobs = max_jobs

    def _sync_to_db(self, job: AnalysisJob) -> None:
        db_service.upsert_job(
            job_id=job.job_id,
            status=job.status,
            stage=job.stage,
            progress_pct=job.progress_pct,
            message=job.message,
            error=job.error,
            result=job.result,
            created_at=job.created_at,
            updated_at=job.updated_at,
        )

    def create_job(
        self,
        job_id: Optional[str] = None,
        task_hint: Optional[str] = None,
        initial_message: str = "Analysis queued..."
    ) -> AnalysisJob:
        with self._lock:
            jid = job_id or f"job_{uuid.uuid4().hex[:10]}"
            job = AnalysisJob(
                job_id=jid,
                status="queued",
                stage="queued",
                progress_pct=5,
                message=initial_message
            )
            self._jobs[jid] = job
            self._prune_old_jobs()
            self._sync_to_db(job)
            return job

    def update_stage(self, job_id: str, stage: str, progress_pct: int, message: str):
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.status = "running"
                job.stage = stage
                job.progress_pct = progress_pct
                job.message = message
                job.updated_at = time.time()
                self._sync_to_db(job)

    def complete_job(
        self,
        job_id: str,
        result: Dict[str, Any],
        overlay_bytes: Optional[bytes] = None,
        report_bytes: Optional[bytes] = None
    ):
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.status = "completed"
                job.stage = "completed"
                job.progress_pct = 100
                job.message = "Analysis completed successfully."
                job.result = result
                job.overlay_bytes = overlay_bytes
                job.report_bytes = report_bytes
                job.updated_at = time.time()
                self._sync_to_db(job)

    def fail_job(self, job_id: str, error_message: str):
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.status = "failed"
                job.stage = "failed"
                job.message = error_message
                job.error = error_message
                job.updated_at = time.time()
                self._sync_to_db(job)

    def get_job(self, job_id: str) -> Optional[AnalysisJob]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is not None:
                return job

        # Fallback to SQLite if server restarted
        persisted = db_service.get_job(job_id)
        if persisted:
            return AnalysisJob(
                job_id=persisted["job_id"],
                status=persisted["status"],
                stage=persisted["stage"],
                progress_pct=persisted["progress_pct"],
                message=persisted["message"] or "",
                error=persisted["error"],
                result=persisted["result"],
                created_at=persisted["created_at"],
                updated_at=persisted["updated_at"],
            )
        return None

    def _prune_old_jobs(self):
        # Keeps store within max_jobs bounds
        if len(self._jobs) > self._max_jobs:
            sorted_keys = sorted(self._jobs.keys(), key=lambda k: self._jobs[k].created_at)
            for k in sorted_keys[:20]:
                self._jobs.pop(k, None)


job_store = JobStore()
