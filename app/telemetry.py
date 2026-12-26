"""Versioned workflow trace, SQLite persistence, and OpenTelemetry GenAI mapping for Overdrive."""

from __future__ import annotations

import json
import sqlite3
from collections import deque
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

TRACE_SCHEMA_VERSION = "1.0"


class WorkflowTrace(BaseModel):
    """Sanitized, versioned telemetry record for a single /analyze execution."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default=TRACE_SCHEMA_VERSION)
    trace_id: str = Field(default_factory=lambda: uuid4().hex[:16])
    timestamp_utc: str = Field(
        default_factory=lambda: datetime.now(UTC).isoformat(timespec="milliseconds")
    )
    provider: str = Field(min_length=1)
    action_mode: Literal["advisory_only"] = "advisory_only"
    safety_status: Literal["pass", "flagged", "blocked"]
    risk_flags: list[str] = Field(default_factory=list)
    status: Literal["ok", "blocked", "error"]
    duration_ms: float = Field(ge=0.0)
    input_bytes: int = Field(ge=0)
    output_bytes: int = Field(ge=0)
    bottleneck_count: int = Field(ge=0)


def to_otel_genai_attributes(trace: WorkflowTrace) -> dict[str, str | int | float]:
    """Map a sanitized WorkflowTrace to OpenTelemetry GenAI semantic-convention attributes.

    Never includes raw user prompts, structured process data, or credentials.
    """
    if ":" in trace.provider:
        system_name, model_name = trace.provider.split(":", 1)
    else:
        system_name, model_name = trace.provider, "default"
    return {
        "gen_ai.system": system_name,
        "gen_ai.request.model": model_name,
        "gen_ai.operation.name": "process_analysis",
        "overdrive.schema_version": trace.schema_version,
        "overdrive.trace_id": trace.trace_id,
        "overdrive.timestamp_utc": trace.timestamp_utc,
        "overdrive.action_mode": trace.action_mode,
        "overdrive.safety_status": trace.safety_status,
        "overdrive.risk_flags": ",".join(trace.risk_flags),
        "overdrive.status": trace.status,
        "overdrive.duration_ms": trace.duration_ms,
        "overdrive.input_bytes": trace.input_bytes,
        "overdrive.output_bytes": trace.output_bytes,
        "overdrive.bottleneck_count": trace.bottleneck_count,
    }


class TraceStore:
    """Thread-safe in-memory ring buffer of recent sanitized workflow traces."""

    def __init__(self, maxlen: int = 100) -> None:
        self._lock = Lock()
        self._traces: deque[WorkflowTrace] = deque(maxlen=maxlen)

    def record(self, trace: WorkflowTrace) -> None:
        with self._lock:
            self._traces.appendleft(trace)

    def recent(
        self,
        limit: int = 20,
        *,
        provider: str | None = None,
        status: str | None = None,
    ) -> list[WorkflowTrace]:
        bounded = max(1, min(limit, 100))
        with self._lock:
            items = list(self._traces)
        if provider is not None:
            needle = provider.strip().lower()
            items = [item for item in items if item.provider.lower().startswith(needle)]
        if status is not None:
            items = [item for item in items if item.status == status]
        return items[:bounded]

    def clear(self) -> None:
        with self._lock:
            self._traces.clear()


class SQLiteTraceStore:
    """Durable, thread-safe SQLite WAL trace store with bounded retention and parameterized queries."""

    def __init__(self, db_path: str | Path, *, max_rows: int = 10_000) -> None:
        if max_rows < 10:
            raise ValueError("max_rows must be at least 10")
        self._path = str(db_path)
        self._max_rows = int(max_rows)
        self._lock = Lock()
        if self._path != ":memory:":
            Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self._path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            if self._path != ":memory:":
                self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute("PRAGMA synchronous=NORMAL;")
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS traces (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    schema_version TEXT NOT NULL,
                    trace_id TEXT NOT NULL UNIQUE,
                    timestamp_utc TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    action_mode TEXT NOT NULL,
                    safety_status TEXT NOT NULL,
                    risk_flags_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    duration_ms REAL NOT NULL,
                    input_bytes INTEGER NOT NULL,
                    output_bytes INTEGER NOT NULL,
                    bottleneck_count INTEGER NOT NULL
                )
                """
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_traces_provider_seq ON traces(provider, seq DESC)"
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_traces_status_seq ON traces(status, seq DESC)"
            )
            self._conn.commit()

    def record(self, trace: WorkflowTrace) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO traces (
                    schema_version, trace_id, timestamp_utc, provider, action_mode,
                    safety_status, risk_flags_json, status, duration_ms,
                    input_bytes, output_bytes, bottleneck_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    trace.schema_version,
                    trace.trace_id,
                    trace.timestamp_utc,
                    trace.provider,
                    trace.action_mode,
                    trace.safety_status,
                    json.dumps(trace.risk_flags),
                    trace.status,
                    trace.duration_ms,
                    trace.input_bytes,
                    trace.output_bytes,
                    trace.bottleneck_count,
                ),
            )
            self._conn.execute(
                """
                DELETE FROM traces
                WHERE seq NOT IN (
                    SELECT seq FROM traces ORDER BY seq DESC LIMIT ?
                )
                """,
                (self._max_rows,),
            )
            self._conn.commit()

    def recent(
        self,
        limit: int = 20,
        *,
        provider: str | None = None,
        status: str | None = None,
    ) -> list[WorkflowTrace]:
        bounded = max(1, min(limit, 100))
        clauses: list[str] = []
        params: list[object] = []
        if provider is not None:
            escaped = (
                provider.strip()
                .lower()
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            clauses.append("LOWER(provider) LIKE ? ESCAPE '\\'")
            params.append(escaped + "%")
        if status is not None:
            clauses.append("status = ?")
            params.append(status)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(bounded)
        query = (
            "SELECT schema_version, trace_id, timestamp_utc, provider, action_mode, "
            "safety_status, risk_flags_json, status, duration_ms, input_bytes, "
            f"output_bytes, bottleneck_count FROM traces {where_sql} ORDER BY seq DESC LIMIT ?"
        )
        with self._lock:
            rows = self._conn.execute(query, params).fetchall()
        return [
            WorkflowTrace(
                schema_version=str(row["schema_version"]),
                trace_id=str(row["trace_id"]),
                timestamp_utc=str(row["timestamp_utc"]),
                provider=str(row["provider"]),
                action_mode=row["action_mode"],
                safety_status=row["safety_status"],
                risk_flags=json.loads(str(row["risk_flags_json"])),
                status=row["status"],
                duration_ms=float(row["duration_ms"]),
                input_bytes=int(row["input_bytes"]),
                output_bytes=int(row["output_bytes"]),
                bottleneck_count=int(row["bottleneck_count"]),
            )
            for row in rows
        ]

    def count(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) FROM traces").fetchone()
            return int(row[0]) if row is not None else 0

    def clear(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM traces")
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()


def create_trace_store(
    db_path: str = "", *, max_rows: int = 10_000
) -> TraceStore | SQLiteTraceStore:
    """Create a persistent SQLiteTraceStore when db_path is configured, else in-memory TraceStore."""
    cleaned = db_path.strip()
    if cleaned:
        return SQLiteTraceStore(cleaned, max_rows=max_rows)
    return TraceStore(maxlen=min(max_rows, 100))


trace_store: TraceStore | SQLiteTraceStore = TraceStore(maxlen=100)
