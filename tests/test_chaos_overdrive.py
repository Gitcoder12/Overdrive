"""xQc / Bruce Schneier chaos fuzzing & concurrent SQLite WAL stress tests for Overdrive."""

from __future__ import annotations

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.config import Settings, get_settings
from app.load_test import run_concurrent_stress_benchmark
from app.main import BoundedTokenBucketLimiter, app, enforce_api_guards, rate_limiter


def test_chaos_deep_json_bomb_nan_and_invalid_utf8_rejected() -> None:
    demo_settings = Settings(llm_provider="demo", rate_limit_rpm=0, api_key=None)
    app.dependency_overrides[get_settings] = lambda: demo_settings
    try:
        client = TestClient(app)
        # 1. Deeply nested JSON (> MAX_PROCESS_DATA_DEPTH=8) -> 422
        nested: dict[str, object] = {"leaf": 1}
        for _ in range(12):
            nested = {"wrap": nested}
        r_deep = client.post(
            "/analyze",
            json={
                "process": "Valid operational workflow text for deep nesting test",
                "data": nested,
            },
        )
        assert r_deep.status_code == 422

        # 2. NaN / Infinity raw JSON -> rejected (422)
        r_nan = client.post(
            "/analyze",
            content=b'{"process":"Valid workflow text for NaN check","data":{"x":NaN}}',
            headers={"Content-Type": "application/json"},
        )
        assert r_nan.status_code == 422

        # 3. Invalid UTF-8 bytes -> rejected cleanly (422), never 500
        r_utf8 = client.post(
            "/analyze",
            content=b'\xff\xfe{"process":"broken"}',
            headers={"Content-Type": "application/json"},
        )
        assert r_utf8.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_chaos_auth_header_fuzzing_and_10k_ip_rate_limiter_memory_cap() -> None:
    secret = "od_" + "chaos_guard_7721"
    guarded = Settings(llm_provider="demo", api_key=secret, rate_limit_rpm=100)
    app.dependency_overrides[get_settings] = lambda: guarded
    rate_limiter.clear()
    try:
        client = TestClient(app)
        for bad_headers in (
            {},
            {"X-API-Key": ""},
            {"X-API-Key": "   "},
            {"Authorization": "Bearer "},
            {"Authorization": "Basic dXNlcjpwYXNz"},
            {"X-API-Key": secret[:-1]},
        ):
            resp = client.get("/traces", headers=bad_headers)
            assert resp.status_code == 401

        # Raw ASGI non-ASCII latin-1 header bytes MUST return 401 (never TypeError 500)
        raw_req = Request(
            {
                "type": "http",
                "method": "GET",
                "path": "/traces",
                "headers": [(b"x-api-key", b"caf\xe9-non-ascii-key")],
                "client": ("127.0.0.1", 12345),
            }
        )
        with pytest.raises(HTTPException) as exc_info:
            enforce_api_guards(raw_req, guarded)
        assert exc_info.value.status_code == 401
    finally:
        app.dependency_overrides.clear()
        rate_limiter.clear()

    # 10,000 distinct synthetic client IPs must stay strictly bounded by max_clients
    limiter = BoundedTokenBucketLimiter(max_clients=256)
    for idx in range(10_000):
        assert limiter.allow(f"10.0.{idx // 256}.{idx % 256}", rpm=60, max_clients=256) is True
    assert len(limiter._buckets) == 256


def test_concurrent_sqlite_wal_and_api_stress_benchmark() -> None:
    report = run_concurrent_stress_benchmark(workers=4, requests_per_worker=5)
    assert report["total_ops"] == 20
    assert report["sqlite_wal"]["errors"] == 0
    assert report["sqlite_wal"]["stored_rows"] == 20
    assert report["api_analyze_demo"]["errors"] == 0
    assert report["api_analyze_demo"]["p99_ms"] >= report["api_analyze_demo"]["p50_ms"]
