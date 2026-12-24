"""Tests for Overdrive multi-provider benchmark harness and failure classifier (OD-2 / OD-3)."""

from __future__ import annotations

import pytest

from app.benchmark import (
    DEFAULT_BENCHMARK_TASKS,
    render_benchmark_markdown,
    run_provider_benchmark,
)
from app.config import Settings
from app.llm.base import LLMProvider, get_provider


class _FailingProvider(LLMProvider):
    def __init__(self, mode: str) -> None:
        self._mode = mode

    @property
    def name(self) -> str:
        return f"broken:{self._mode}"

    def complete(self, system: str, user: str, max_tokens: int) -> str:
        _ = (system, user, max_tokens)
        if self._mode == "exception":
            raise TimeoutError("upstream timeout")
        if self._mode == "malformed":
            return "{not valid json"
        if self._mode == "schema":
            return '{"bottlenecks": [], "summary": "too few"}'
        return "Here is plain prose without JSON"


def test_benchmark_compares_demo_and_failure_modes_fairly() -> None:
    demo = get_provider(Settings(llm_provider="demo"))
    report = run_provider_benchmark(
        [
            demo,
            _FailingProvider("exception"),
            _FailingProvider("malformed"),
            _FailingProvider("schema"),
            _FailingProvider("prose"),
        ],
        tasks=DEFAULT_BENCHMARK_TASKS[:3],
    )
    assert report["task_count"] == 3
    by_name = {row["provider"]: row for row in report["providers"]}

    assert by_name["demo:heuristic-v1"]["schema_valid_rate"] == 1.0
    assert by_name["demo:heuristic-v1"]["simulated"] is True
    assert by_name["demo:heuristic-v1"]["failure_breakdown"] == {}

    assert by_name["broken:exception"]["failure_breakdown"] == {"provider_error": 3}
    assert by_name["broken:malformed"]["failure_breakdown"] == {"malformed_json": 3}
    assert by_name["broken:schema"]["failure_breakdown"] == {"schema_violation": 3}
    assert by_name["broken:prose"]["failure_breakdown"] == {"non_json_output": 3}

    md = render_benchmark_markdown(report)
    assert "# Overdrive Multi-Provider Benchmark Report" in md
    assert "`demo:heuristic-v1`" in md
    assert "provider_error:3" in md


def test_benchmark_rejects_empty_providers_or_tasks() -> None:
    demo = get_provider(Settings(llm_provider="demo"))
    with pytest.raises(ValueError, match="providers"):
        run_provider_benchmark([])
    with pytest.raises(ValueError, match="tasks"):
        run_provider_benchmark([demo], tasks=[])
