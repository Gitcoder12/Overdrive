"""Tests for Overdrive OD-1 SQLite persistent trace store and OpenTelemetry GenAI mapping."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app
from app.telemetry import (
    TRACE_SCHEMA_VERSION,
    SQLiteTraceStore,
    WorkflowTrace,
    create_trace_store,
    to_otel_genai_attributes,
    trace_store,
)


def _sample_trace(
    *,
    provider: str = "demo:heuristic-v1",
    status: str = "ok",
    safety_status: str = "pass",
    duration_ms: float = 12.5,
) -> WorkflowTrace:
    return WorkflowTrace(
        provider=provider,
        safety_status=safety_status,  # type: ignore[arg-type]
        status=status,  # type: ignore[arg-type]
        duration_ms=duration_ms,
        input_bytes=256,
        output_bytes=1024,
        bottleneck_count=3 if status == "ok" else 0,
    )


def test_sqlite_trace_store_persists_across_restarts(tmp_path: Path) -> None:
    db_file = tmp_path / "traces.db"
    store1 = SQLiteTraceStore(db_file, max_rows=100)
    t1 = _sample_trace(provider="openai:gpt-4o-mini", status="ok", duration_ms=41.2)
    t2 = _sample_trace(provider="google:gemini-2.5-flash", status="error", duration_ms=99.0)
    store1.record(t1)
    store1.record(t2)
    store1.close()

    store2 = SQLiteTraceStore(db_file, max_rows=100)
    try:
        rows = store2.recent(limit=10)
        assert [row.trace_id for row in rows] == [t2.trace_id, t1.trace_id]
        assert store2.count() == 2

        google_only = store2.recent(limit=10, provider="google")
        assert len(google_only) == 1
        assert google_only[0].trace_id == t2.trace_id

        ok_only = store2.recent(limit=10, status="ok")
        assert len(ok_only) == 1
        assert ok_only[0].trace_id == t1.trace_id

        # SQL-injection-like filter must remain parameterized and return safely.
        injected = store2.recent(limit=10, provider="'; DROP TABLE traces; --")
        assert injected == []
        assert store2.count() == 2
    finally:
        store2.close()


def test_sqlite_trace_store_enforces_retention_cap_and_concurrency(tmp_path: Path) -> None:
    db_file = tmp_path / "bounded.db"
    store = SQLiteTraceStore(db_file, max_rows=50)
    try:

        def _write(idx: int) -> None:
            store.record(_sample_trace(duration_ms=float(idx)))

        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(_write, range(120)))

        assert store.count() == 50
        recent = store.recent(limit=100)
        assert len(recent) == 50
    finally:
        store.close()


def test_create_trace_store_factory_selects_memory_or_sqlite(tmp_path: Path) -> None:
    mem = create_trace_store("")
    assert not isinstance(mem, SQLiteTraceStore)

    db = create_trace_store(str(tmp_path / "factory.db"), max_rows=100)
    assert isinstance(db, SQLiteTraceStore)
    db.close()


def test_otel_genai_semantic_convention_mapping_and_endpoint() -> None:
    trace = _sample_trace(provider="google:gemini-2.5-flash", status="ok", duration_ms=23.4)
    attrs = to_otel_genai_attributes(trace)
    assert attrs["gen_ai.system"] == "google"
    assert attrs["gen_ai.request.model"] == "gemini-2.5-flash"
    assert attrs["overdrive.schema_version"] == TRACE_SCHEMA_VERSION
    assert attrs["overdrive.action_mode"] == "advisory_only"
    assert attrs["overdrive.duration_ms"] == 23.4

    trace_store.clear()
    app.dependency_overrides[get_settings] = lambda: Settings(llm_provider="demo")
    try:
        client = TestClient(app)
        res = client.post(
            "/analyze",
            json={
                "process": "Nightly batch inventory sync with manual approval queue and single QA station.",
                "data": {"daily_orders": 1200},
            },
        )
        assert res.status_code == 200

        otel_res = client.get("/traces?limit=5&provider=demo&status=ok&format=otel")
        assert otel_res.status_code == 200
        body = otel_res.json()
        assert body["format"] == "opentelemetry_genai"
        assert len(body["spans"]) == 1
        assert body["spans"][0]["gen_ai.system"] == "demo"
        assert body["spans"][0]["gen_ai.request.model"] == "heuristic-v1"
    finally:
        app.dependency_overrides.clear()
