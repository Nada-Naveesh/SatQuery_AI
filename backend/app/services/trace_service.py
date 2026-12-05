import re
import json
import time
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone

from backend.app.config import settings
from backend.app.services.db_service import db_service

TRACES_DIR = Path(settings.BASE_DIR) / "logs" / "traces"
TRACE_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{4,96}$")


class TraceService:
    """
    Cryptographically verifiable and auditable trace logging service.
    Persists complete agentic DAG execution records to both SQLite and JSON audit logs
    with strict path traversal guards.
    """

    def __init__(self, traces_dir: Optional[Path] = None):
        self.traces_dir = (traces_dir or TRACES_DIR).resolve()
        self.traces_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def validate_trace_id(trace_id: str) -> str:
        tid = (trace_id or "").strip()
        if not TRACE_ID_PATTERN.match(tid):
            raise ValueError(f"Invalid trace_id format: '{trace_id}'")
        return tid

    def _safe_trace_path(self, trace_id: str) -> Path:
        tid = self.validate_trace_id(trace_id)
        candidate = (self.traces_dir / f"{tid}.json").resolve()
        if candidate.parent != self.traces_dir:
            raise ValueError("Path traversal blocked in trace lookup.")
        return candidate

    def _compute_integrity_hash(self, trace_data: Dict[str, Any]) -> str:
        serialized = json.dumps(trace_data, sort_keys=True)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def save_trace(self, trace_id: str, trace_data: Dict[str, Any]) -> str:
        tid = self.validate_trace_id(trace_id)
        trace_copy = dict(trace_data)
        if "integrity_hash" not in trace_copy:
            trace_copy["integrity_hash"] = self._compute_integrity_hash(trace_data)
        trace_copy["persisted_at"] = datetime.now(timezone.utc).isoformat()

        file_path = self._safe_trace_path(tid)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(trace_copy, f, indent=2)

        db_service.save_trace(tid, trace_copy, time.time())
        return str(file_path)

    def get_trace(self, trace_id: str) -> Optional[Dict[str, Any]]:
        try:
            file_path = self._safe_trace_path(trace_id)
        except ValueError:
            return None

        db_rec = db_service.get_trace(trace_id)
        if db_rec is not None:
            return db_rec

        if not file_path.exists():
            return None
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def list_traces(self, limit: int = 50) -> List[Dict[str, Any]]:
        db_traces = db_service.list_traces(limit=limit)
        if db_traces:
            return db_traces

        traces = []
        if not self.traces_dir.exists():
            return []

        trace_files = sorted(self.traces_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        for tf in trace_files[:limit]:
            try:
                with open(tf, "r", encoding="utf-8") as f:
                    data = json.load(f)
                task = data.get("detected_task") or data.get("task_type")
                exec_ms = data.get("total_execution_time_ms") or data.get("execution_time_ms")
                ihash = data.get("integrity_hash") or ""
                traces.append({
                    "trace_id": data.get("trace_id", tf.stem),
                    "detected_task": task,
                    "task_type": task,
                    "input_configuration": data.get("input_configuration"),
                    "total_execution_time_ms": exec_ms,
                    "execution_time_ms": exec_ms,
                    "timestamp": data.get("timestamp"),
                    "integrity_hash": (ihash[:16] + "...") if ihash else None,
                    "tools_count": len(data.get("tools_executed", []))
                })
            except Exception:
                continue
        return traces


trace_service = TraceService()
