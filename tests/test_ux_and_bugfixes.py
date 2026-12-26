"""Regression tests for truthful /health readiness, UI workbench flow, 502 tracing, SQLite wiring, and Ollama cleanup."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

import app as app_pkg
from app.config import Settings, get_settings
from app.llm.providers import OllamaProvider
from app.main import SYSTEM_PROMPT, app
from app.telemetry import SQLiteTraceStore, WorkflowTrace, trace_store


def _valid_json_completion() -> str:
    return (
        '{"bottlenecks": ['
        '{"rank": 1, "name": "Step A", "severity": "high", "root_cause": "Queue", '
        '"fix": "Parallelize", "roi_estimate": "Requires measurement", "confidence": 0.8},'
        '{"rank": 2, "name": "Step B", "severity": "medium", "root_cause": "Handoff", '
        '"fix": "Automate", "roi_estimate": "Requires measurement", "confidence": 0.7},'
        '{"rank": 3, "name": "Step C", "severity": "low", "root_cause": "Batching", '
        '"fix": "Stream", "roi_estimate": "Requires measurement", "confidence": 0.6}'
        '], "summary": "Three candidate bottlenecks."}'
    )


@pytest.mark.parametrize(
    ("provider", "expected_env"),
    [
        ("anthropic", "ANTHROPIC_API_KEY"),
        ("openai", "OPENAI_API_KEY"),
        ("google", "GOOGLE_API_KEY"),
        ("groq", "GROQ_API_KEY"),
    ],
)
def test_health_reports_not_ready_when_remote_api_key_missing(
    provider: str, expected_env: str
) -> None:
    test_settings = Settings(llm_provider=provider)
    app.dependency_overrides[get_settings] = lambda: test_settings
    try:
        client = TestClient(app)
        res = client.get("/health")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["service"] == "overdrive"
        assert body["action_mode"] == "advisory_only"
        assert body["provider"] == provider
        assert body["provider_ready"] is False
        assert body["demo_mode"] is False
        assert body["auth_required"] is False
        assert expected_env in body["provider_setup_hint"]
        assert "LLM_PROVIDER=demo" in body["provider_setup_hint"]
        assert "make demo" in body["provider_setup_hint"]
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize(
    ("settings_kwargs", "expected_demo"),
    [
        ({"llm_provider": "demo"}, True),
        ({"llm_provider": "ollama"}, False),
        ({"llm_provider": "anthropic", "anthropic_api_key": "test-key"}, False),
        ({"llm_provider": "openai", "openai_api_key": "test-key"}, False),
        ({"llm_provider": "google", "google_api_key": "test-key"}, False),
        ({"llm_provider": "groq", "groq_api_key": "test-key"}, False),
    ],
)
def test_health_reports_ready_for_demo_ollama_and_configured_remote_providers(
    settings_kwargs: dict[str, str], expected_demo: bool
) -> None:
    test_settings = Settings(**settings_kwargs)  # type: ignore[arg-type]
    app.dependency_overrides[get_settings] = lambda: test_settings
    try:
        client = TestClient(app)
        res = client.get("/health")
        assert res.status_code == 200
        body = res.json()
        assert body["provider_ready"] is True
        assert body["provider_setup_hint"] == ""
        assert body["demo_mode"] is expected_demo
        assert body["auth_required"] is False
    finally:
        app.dependency_overrides.clear()


def test_health_reports_auth_required_without_leaking_key() -> None:
    secret = "od_" + "health_auth_secret_42"
    test_settings = Settings(llm_provider="demo", api_key=secret)
    app.dependency_overrides[get_settings] = lambda: test_settings
    try:
        client = TestClient(app)
        res = client.get("/health")
        assert res.status_code == 200
        body = res.json()
        assert body["auth_required"] is True
        assert secret not in res.text
    finally:
        app.dependency_overrides.clear()


def test_workbench_html_contains_step_1_2_3_flow_and_helpers() -> None:
    client = TestClient(app)
    res = client.get("/")
    assert res.status_code == 200
    html = res.text
    for expected in (
        "Overdrive",
        "Simulated Demo Mode",
        "Read-only advisor",
        "1. Describe the workflow you want to speed up",
        "2. Optional metrics / numbers (JSON — leave blank if you don't have any)",
        "3. Analyze Bottlenecks",
        "Format JSON",
        "Copy Report",
        "X-API-Key",
        "Analyzing workflow for bottlenecks…",
        'target="_blank" rel="noopener"',
        "5000 chars · min 10",
    ):
        assert expected in html


@pytest.mark.parametrize(
    "bad_output",
    [
        "Sorry, I cannot comply.",
        "{malformed json",
        "[]",
        "Here is JSON: " + _valid_json_completion(),
        _valid_json_completion() + " trailing prose",
        12345,
        "x" * 70_000,
    ],
)
def test_analyze_records_error_trace_on_all_502_output_failures(bad_output: object) -> None:
    trace_store.clear()
    fake_llm = MagicMock()
    fake_llm.name = "fake:bad-output"
    fake_llm.complete.return_value = bad_output

    app.dependency_overrides[get_settings] = lambda: Settings(llm_provider="demo")
    try:
        client = TestClient(app)
        with patch("app.main.get_provider", return_value=fake_llm):
            res = client.post(
                "/analyze",
                json={
                    "process": "Order fulfillment pipeline with nightly batch sync and QA queue."
                },
            )
        assert res.status_code == 502
        recent = trace_store.recent(limit=5)
        assert len(recent) == 1
        assert recent[0].status == "error"
        assert recent[0].provider == "fake:bad-output"
    finally:
        app.dependency_overrides.clear()
        trace_store.clear()


def test_trace_db_path_end_to_end_sqlite_persistence(tmp_path: Path) -> None:
    db_file = tmp_path / "e2e_traces.db"
    test_settings = Settings(
        llm_provider="demo",
        trace_db_path=str(db_file),
        trace_max_rows=100,
    )
    app.dependency_overrides[get_settings] = lambda: test_settings
    try:
        client = TestClient(app)
        analyze_res = client.post(
            "/analyze",
            json={
                "process": "Warehouse picking workflow with nightly batch sync and manual approval queue.",
                "data": {"daily_orders": 500},
            },
        )
        assert analyze_res.status_code == 200
        trace_id = analyze_res.json()["trace"]["trace_id"]

        traces_res = client.get("/traces?limit=5&provider=demo")
        assert traces_res.status_code == 200
        returned_ids = [item["trace_id"] for item in traces_res.json()["traces"]]
        assert trace_id in returned_ids

        # Verify persisted directly on disk in SQLite
        reopened = SQLiteTraceStore(db_file, max_rows=100)
        try:
            disk_ids = [item.trace_id for item in reopened.recent(limit=10)]
            assert trace_id in disk_ids
        finally:
            reopened.close()
    finally:
        app.dependency_overrides.clear()


def test_sqlite_like_wildcards_are_escaped_literally(tmp_path: Path) -> None:
    db_file = tmp_path / "wildcards.db"
    store = SQLiteTraceStore(db_file, max_rows=100)
    try:
        store.record(
            WorkflowTrace(
                provider="demo:heuristic-v1",
                safety_status="pass",
                status="ok",
                duration_ms=5.0,
                input_bytes=64,
                output_bytes=128,
                bottleneck_count=3,
            )
        )
        assert store.recent(limit=10, provider="%") == []
        assert store.recent(limit=10, provider="demo_") == []
        assert len(store.recent(limit=10, provider="demo:")) == 1
    finally:
        store.close()


def test_ollama_provider_closes_httpx_client_via_context_manager() -> None:
    mock_response = MagicMock()
    mock_response.json.return_value = {"message": {"content": '{"ok": true}'}}

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_response

    provider = OllamaProvider(Settings(llm_provider="ollama", provider_timeout_seconds=12.0))
    with patch("httpx.Client", return_value=mock_client) as client_ctor:
        result = provider.complete("sys", "usr", 256)

    assert result == '{"ok": true}'
    client_ctor.assert_called_once_with(timeout=12.0)
    mock_client.__enter__.assert_called_once()
    mock_client.__exit__.assert_called_once()


def test_version_alignment_and_no_markdown_fence_prompt_instruction() -> None:
    assert app_pkg.__version__ == "1.1.0"
    assert Settings().app_version == "1.1.0"
    assert "markdown code fences" in SYSTEM_PROMPT.lower()
