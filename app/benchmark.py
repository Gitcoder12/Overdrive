"""Fair multi-provider benchmarking and failure classification harness for Overdrive (OD-2 / OD-3).

Evaluates explicitly supplied LLMProvider instances against identical operational
process tasks using the exact strict JSON + Pydantic contract enforced by /analyze.
Never silently switches or falls back between providers.
"""

from __future__ import annotations

import json
import time
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from app.llm.base import LLMProvider
from app.main import MAX_LLM_RESPONSE_BYTES, SYSTEM_PROMPT, AnalyzeResponse

FailureCategory = Literal[
    "provider_error",
    "non_text_output",
    "oversized_response",
    "non_json_output",
    "malformed_json",
    "schema_violation",
]


@dataclass(frozen=True)
class BenchmarkTask:
    """One reproducible process-analysis benchmark case."""

    task_id: str
    process: str
    data: dict[str, Any] | None = None


DEFAULT_BENCHMARK_TASKS: tuple[BenchmarkTask, ...] = (
    BenchmarkTask(
        task_id="ecom-fulfillment",
        process=(
            "E-commerce fulfillment pipeline: nightly batch inventory sync, printed pick slips "
            "every 2 hours, manual QA at 2 packing stations, and carrier handoff."
        ),
        data={"daily_orders": 1450, "qa_stations": 2, "avg_ship_hours": 19.2},
    ),
    BenchmarkTask(
        task_id="saas-cicd",
        process=(
            "SaaS release pipeline: sequential integration tests on a single shared staging DB "
            "(48 min), manual Jira security approval queue, weekly Friday release train."
        ),
        data={"prs_per_week": 64, "ci_duration_min": 48, "flaky_test_rate_pct": 18},
    ),
    BenchmarkTask(
        task_id="it-support",
        process=(
            "Enterprise IT support: L1 manually copies email/Slack logs into Jira, 62% escalate "
            "to L2 due to missing runbooks, L2 waits on DBA approval for read-only diagnostics."
        ),
        data={"daily_tickets": 480, "l1_agents": 10, "escalation_rate_pct": 62},
    ),
    BenchmarkTask(
        task_id="hospital-triage",
        process=(
            "Emergency department intake: paper triage forms re-typed into EHR, single lab "
            "phlebotomy queue, manual bed-availability phone calls to inpatient wards."
        ),
        data={"daily_patients": 210, "avg_wait_min": 74, "lab_turnaround_min": 52},
    ),
    BenchmarkTask(
        task_id="cold-chain",
        process=(
            "Perishable delivery hub: manual temperature clipboard checks at loading dock, "
            "fixed 4-hour dispatch batches, delayed rework when thermal seals fail inspection."
        ),
        data={"daily_shipments": 620, "spoilage_rework_pct": 6.8, "batch_window_hours": 4},
    ),
)


def _classify_response(
    provider_name: str, raw_text: object
) -> tuple[AnalyzeResponse | None, FailureCategory | None]:
    if not isinstance(raw_text, str):
        return None, "non_text_output"
    try:
        encoded = raw_text.encode("utf-8")
    except UnicodeEncodeError:
        return None, "non_text_output"
    if len(encoded) > MAX_LLM_RESPONSE_BYTES:
        return None, "oversized_response"

    start_idx = raw_text.find("{")
    if start_idx == -1 or raw_text[:start_idx].strip():
        return None, "non_json_output"
    try:
        parsed, end_idx = json.JSONDecoder().raw_decode(raw_text[start_idx:])
    except json.JSONDecodeError:
        return None, "malformed_json"
    if raw_text[start_idx + end_idx :].strip() or not isinstance(parsed, dict):
        return None, "non_json_output"

    try:
        validated = AnalyzeResponse.model_validate({**parsed, "provider": provider_name})
    except (TypeError, ValueError):
        return None, "schema_violation"
    return validated, None


def _percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    idx = min(len(sorted_values) - 1, int(pct * len(sorted_values)))
    return round(sorted_values[idx], 2)


def run_provider_benchmark(
    providers: Sequence[LLMProvider],
    *,
    tasks: Sequence[BenchmarkTask] = DEFAULT_BENCHMARK_TASKS,
    max_tokens: int = 1200,
) -> dict[str, Any]:
    """Benchmark multiple providers fairly across identical process-analysis tasks."""
    if not providers:
        raise ValueError("providers must contain at least one LLMProvider")
    if not tasks:
        raise ValueError("tasks must contain at least one BenchmarkTask")

    provider_reports: list[dict[str, Any]] = []
    for provider in providers:
        latencies: list[float] = []
        failures: Counter[str] = Counter()
        valid_count = 0
        total_bottlenecks = 0
        task_rows: list[dict[str, Any]] = []

        for task in tasks:
            payload = json.dumps(
                {"process_description": task.process, "process_data": task.data},
                ensure_ascii=False,
                allow_nan=False,
            )
            started = time.perf_counter()
            failure_cat: FailureCategory | None = None
            validated: AnalyzeResponse | None = None
            try:
                raw_text = provider.complete(SYSTEM_PROMPT, payload, max_tokens)
            except Exception:
                failure_cat = "provider_error"
            else:
                validated, failure_cat = _classify_response(provider.name, raw_text)

            elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
            latencies.append(elapsed_ms)
            if validated is not None:
                valid_count += 1
                total_bottlenecks += len(validated.bottlenecks)
            elif failure_cat is not None:
                failures[failure_cat] += 1

            task_rows.append(
                {
                    "task_id": task.task_id,
                    "valid": validated is not None,
                    "failure_category": failure_cat,
                    "duration_ms": elapsed_ms,
                    "bottleneck_count": len(validated.bottlenecks) if validated else 0,
                }
            )

        sorted_lat = sorted(latencies)
        provider_reports.append(
            {
                "provider": provider.name,
                "simulated": provider.name.startswith("demo:"),
                "tasks_run": len(tasks),
                "schema_valid": valid_count,
                "schema_valid_rate": round(valid_count / len(tasks), 4),
                "p50_latency_ms": _percentile(sorted_lat, 0.50),
                "p95_latency_ms": _percentile(sorted_lat, 0.95),
                "mean_bottlenecks": round(total_bottlenecks / valid_count, 2)
                if valid_count
                else 0.0,
                "failure_breakdown": dict(sorted(failures.items())),
                "tasks": task_rows,
            }
        )

    return {
        "schema_version": "1.0",
        "task_count": len(tasks),
        "providers": provider_reports,
    }


def render_benchmark_markdown(report: dict[str, Any]) -> str:
    """Render a fair, side-by-side Markdown comparison table for benchmark results."""
    lines = [
        "# Overdrive Multi-Provider Benchmark Report",
        "",
        f"- **Tasks per provider:** {report['task_count']}",
        "",
        "| Provider | Valid Rate | p50 (ms) | p95 (ms) | Avg Bottlenecks | Failures |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for row in report["providers"]:
        fail_str = (
            ", ".join(f"{k}:{v}" for k, v in row["failure_breakdown"].items())
            if row["failure_breakdown"]
            else "none"
        )
        lines.append(
            f"| `{row['provider']}` | {row['schema_valid']}/{row['tasks_run']} "
            f"({row['schema_valid_rate']:.0%}) | {row['p50_latency_ms']} | "
            f"{row['p95_latency_ms']} | {row['mean_bottlenecks']} | {fail_str} |"
        )
    lines.append("")
    return "\n".join(lines)
