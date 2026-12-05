"""
SatQuery AI - Lightweight SQLite Persistence Service
Persists execution traces and asynchronous analysis jobs across server restarts
with indexed queries and thread-safe connection handling.
"""

import json
import sqlite3
import threading
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional

from backend.app.config import settings

logger = logging.getLogger(__name__)


class DatabaseService:
    """Thread-safe SQLite persistence for traces and analysis jobs."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or settings.SQLITE_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS traces (
                        trace_id TEXT PRIMARY KEY,
                        detected_task TEXT,
                        execution_time_ms REAL,
                        timestamp TEXT,
                        integrity_hash TEXT,
                        tools_count INTEGER,
                        payload_json TEXT NOT NULL,
                        created_at REAL NOT NULL
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_traces_created_at ON traces(created_at DESC)"
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS jobs (
                        job_id TEXT PRIMARY KEY,
                        status TEXT NOT NULL,
                        stage TEXT NOT NULL,
                        progress_pct INTEGER NOT NULL,
                        message TEXT,
                        error TEXT,
                        result_json TEXT,
                        created_at REAL NOT NULL,
                        updated_at REAL NOT NULL
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_jobs_updated_at ON jobs(updated_at DESC)"
                )
                conn.commit()
            finally:
                conn.close()

    def save_trace(self, trace_id: str, trace_data: Dict[str, Any], created_at: float) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO traces (
                        trace_id, detected_task, execution_time_ms, timestamp,
                        integrity_hash, tools_count, payload_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        trace_id,
                        trace_data.get("detected_task") or trace_data.get("task_type"),
                        float(trace_data.get("total_execution_time_ms") or 0.0),
                        trace_data.get("timestamp"),
                        trace_data.get("integrity_hash"),
                        len(trace_data.get("tools_executed", [])),
                        json.dumps(trace_data),
                        created_at,
                    ),
                )
                conn.commit()
            except Exception as err:
                logger.warning("Failed to save trace %s to SQLite: %s", trace_id, err)
            finally:
                conn.close()

    def get_trace(self, trace_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT payload_json FROM traces WHERE trace_id = ?", (trace_id,)
                ).fetchone()
                if row:
                    return json.loads(row["payload_json"])
            except Exception as err:
                logger.warning("Failed to read trace %s from SQLite: %s", trace_id, err)
            finally:
                conn.close()
        return None

    def list_traces(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    """
                    SELECT trace_id, detected_task, execution_time_ms, timestamp,
                           integrity_hash, tools_count, payload_json
                    FROM traces
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (int(limit),),
                ).fetchall()
                results: List[Dict[str, Any]] = []
                for row in rows:
                    payload = json.loads(row["payload_json"])
                    ihash = row["integrity_hash"] or ""
                    results.append(
                        {
                            "trace_id": row["trace_id"],
                            "detected_task": row["detected_task"],
                            "task_type": row["detected_task"],
                            "input_configuration": payload.get("input_configuration"),
                            "total_execution_time_ms": row["execution_time_ms"],
                            "execution_time_ms": row["execution_time_ms"],
                            "timestamp": row["timestamp"],
                            "integrity_hash": (ihash[:16] + "...") if ihash else None,
                            "tools_count": row["tools_count"],
                        }
                    )
                return results
            except Exception as err:
                logger.warning("Failed to list traces from SQLite: %s", err)
                return []
            finally:
                conn.close()

    def upsert_job(
        self,
        job_id: str,
        status: str,
        stage: str,
        progress_pct: int,
        message: str,
        error: Optional[str],
        result: Optional[Dict[str, Any]],
        created_at: float,
        updated_at: float,
    ) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO jobs (
                        job_id, status, stage, progress_pct, message,
                        error, result_json, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        job_id,
                        status,
                        stage,
                        int(progress_pct),
                        message,
                        error,
                        json.dumps(result) if result is not None else None,
                        created_at,
                        updated_at,
                    ),
                )
                conn.commit()
            except Exception as err:
                logger.warning("Failed to persist job %s to SQLite: %s", job_id, err)
            finally:
                conn.close()

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT * FROM jobs WHERE job_id = ?", (job_id,)
                ).fetchone()
                if not row:
                    return None
                return {
                    "job_id": row["job_id"],
                    "status": row["status"],
                    "stage": row["stage"],
                    "progress_pct": row["progress_pct"],
                    "message": row["message"],
                    "error": row["error"],
                    "result": json.loads(row["result_json"]) if row["result_json"] else None,
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            except Exception as err:
                logger.warning("Failed to fetch job %s from SQLite: %s", job_id, err)
                return None
            finally:
                conn.close()


db_service = DatabaseService()
