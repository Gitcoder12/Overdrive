"""Tests for Overdrive CPVR metrics, statistical regression gate, API-key auth, and rate limiting."""

from __future__ import annotations

import logging

from fastapi.testclient import TestClient

from app.benchmark import (
    DEFAULT_BENCHMARK_TASKS,
    PricingSpec,
    detect_benchmark_regression,
    render_benchmark_markdown,
    run_provider_benchmark,
)
from app.config import Settings, get_settings
from app.llm import get_provider
from app.main import BoundedTokenBucketLimiter, app, rate_limiter


class _FailingProvider:
    @property
    def name(self) -> str:
        return "openai:broken"

    def complete(self, system_prompt: str, user_prompt: str, max_tokens: int) -> str:
        _ = (system_prompt, user_prompt, max_tokens)
        return "not json"


def test_cpvr_and_markdown_table_for_paid_and_failing_providers() -> None:
    demo_provider = get_provider(Settings(llm_provider="demo"))
    report = run_provider_benchmark(
        [demo_provider, _FailingProvider()],
        tasks=DEFAULT_BENCHMARK_TASKS[:3],
        pricing={
            "demo": PricingSpec(input_per_1m_usd=1.0, output_per_1m_usd=2.0),
            "openai": PricingSpec(input_per_1m_usd=1.0, output_per_1m_usd=2.0),
        },
    )
    demo_row, bad_row = report["providers"]
    assert demo_row["schema_valid"] == 3
    assert demo_row["cpvr_usd"] is not None
    assert demo_row["cpvr_usd"] > 0.0
    assert bad_row["schema_valid"] == 0
    assert bad_row["cpvr_usd"] is None
    assert bad_row["estimated_cost_usd"] > 0.0

    md = render_benchmark_markdown(report)
    assert "CPVR (USD)" in md
    assert "n/a" in md


def test_regression_detector_flags_schema_and_latency_regressions() -> None:
    baseline = {
        "tasks_run": 30,
        "schema_valid": 29,
        "p95_latency_ms": 120.0,
        "tasks": [{"duration_ms": 100.0 + (i % 5) * 5.0} for i in range(30)],
    }
    good_candidate = {
        "tasks_run": 30,
        "schema_valid": 29,
        "p95_latency_ms": 125.0,
        "tasks": [{"duration_ms": 102.0 + (i % 5) * 5.0} for i in range(30)],
    }
    ok_res = detect_benchmark_regression(baseline, good_candidate)
    assert ok_res["regressed"] is False

    bad_schema = {
        "tasks_run": 30,
        "schema_valid": 15,
        "p95_latency_ms": 120.0,
        "tasks": [{"duration_ms": 100.0} for _ in range(30)],
    }
    reg_schema = detect_benchmark_regression(baseline, bad_schema)
    assert reg_schema["regressed"] is True
    assert reg_schema["schema_regressed"] is True

    bad_latency = {
        "tasks_run": 30,
        "schema_valid": 29,
        "p95_latency_ms": 400.0,
        "tasks": [{"duration_ms": 380.0 + (i % 4) * 10.0} for i in range(30)],
    }
    reg_lat = detect_benchmark_regression(baseline, bad_latency)
    assert reg_lat["regressed"] is True
    assert reg_lat["latency_regressed"] is True


def test_optional_api_key_auth_and_bounded_rate_limiter(caplog) -> None:
    secret_key = "od_" + "secret_test_key_9981"
    test_settings = Settings(
        llm_provider="demo",
        api_key=secret_key,
        rate_limit_rpm=2,
        rate_limit_max_clients=32,
    )
    app.dependency_overrides[get_settings] = lambda: test_settings
    rate_limiter.clear()
    try:
        client = TestClient(app)
        # /health remains public
        assert client.get("/health").status_code == 200

        # Missing or wrong key -> 401 and secret NEVER logged
        with caplog.at_level(logging.WARNING):
            r_no_key = client.get("/traces")
            r_wrong = client.get("/traces", headers={"X-API-Key": "wrong-key-value"})
        assert r_no_key.status_code == 401
        assert r_wrong.status_code == 401
        assert secret_key not in caplog.text
        assert "wrong-key-value" not in caplog.text

        # Valid X-API-Key and Bearer token succeed up to RPM limit (2), then 429
        r1 = client.get("/traces", headers={"X-API-Key": secret_key})
        r2 = client.get("/traces", headers={"Authorization": f"Bearer {secret_key}"})
        r3 = client.get("/traces", headers={"X-API-Key": secret_key})
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r3.status_code == 429
    finally:
        app.dependency_overrides.clear()
        rate_limiter.clear()


def test_bounded_token_bucket_evicts_oldest_clients() -> None:
    limiter = BoundedTokenBucketLimiter(max_clients=4)
    for i in range(10):
        assert limiter.allow(f"client-{i}", rpm=5, max_clients=4) is True
    assert len(limiter._buckets) == 4
