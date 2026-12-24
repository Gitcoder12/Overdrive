"""Versioned workflow trace and telemetry schema for Overdrive."""

from __future__ import annotations

from collections import deque
from datetime import UTC, datetime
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


class TraceStore:
    """Thread-safe in-memory ring buffer of recent sanitized workflow traces."""

    def __init__(self, maxlen: int = 100) -> None:
        self._lock = Lock()
        self._traces: deque[WorkflowTrace] = deque(maxlen=maxlen)

    def record(self, trace: WorkflowTrace) -> None:
        with self._lock:
            self._traces.appendleft(trace)

    def recent(self, limit: int = 20) -> list[WorkflowTrace]:
        bounded = max(1, min(limit, 100))
        with self._lock:
            return list(self._traces)[:bounded]

    def clear(self) -> None:
        with self._lock:
            self._traces.clear()


trace_store = TraceStore(maxlen=100)
