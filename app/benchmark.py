"""Fair multi-provider benchmarking and failure classification harness for Overdrive (OD-2 / OD-3).

Evaluates explicitly supplied LLMProvider instances against identical operational
process tasks using the exact strict JSON + Pydantic contract enforced by /analyze.
Never silently switches or falls back between providers.
"""

from __future__ import annotations

import json
import math
import random
import time
from collections import Counter
from collections.abc import Mapping, Sequence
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


@dataclass(frozen=True)
class PricingSpec:
    """Reference per-1M-token USD pricing for Cost-Per-Valid-Response (CPVR) estimation."""

    input_per_1m_usd: float
    output_per_1m_usd: float


DEFAULT_PROVIDER_PRICING: dict[str, PricingSpec] = {
    "demo": PricingSpec(0.0, 0.0),
    "ollama": PricingSpec(0.0, 0.0),
    "google": PricingSpec(0.15, 0.60),
    "openai": PricingSpec(0.15, 0.60),
    "anthropic": PricingSpec(3.00, 15.00),
    "groq": PricingSpec(0.05, 0.08),
}


def estimate_token_count(text: str) -> int:
    """Deterministic lightweight token approximation (~4 chars/token) when API usage is absent."""
    if not text:
        return 0
    return max(1, (len(text.encode("utf-8")) + 3) // 4)


def _resolve_pricing(
    provider_name: str, pricing_overrides: Mapping[str, PricingSpec] | None = None
) -> PricingSpec:
    prefix = provider_name.split(":", 1)[0].strip().lower()
    if pricing_overrides:
        if provider_name in pricing_overrides:
            return pricing_overrides[provider_name]
        if prefix in pricing_overrides:
            return pricing_overrides[prefix]
    return DEFAULT_PROVIDER_PRICING.get(prefix, PricingSpec(0.0, 0.0))


def run_provider_benchmark(
    providers: Sequence[LLMProvider],
    *,
    tasks: Sequence[BenchmarkTask] = DEFAULT_BENCHMARK_TASKS,
    max_tokens: int = 1200,
    pricing: Mapping[str, PricingSpec] | None = None,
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
        total_input_tokens = 0
        total_output_tokens = 0
        spec = _resolve_pricing(provider.name, pricing)
        task_rows: list[dict[str, Any]] = []

        for task in tasks:
            payload = json.dumps(
                {"process_description": task.process, "process_data": task.data},
                ensure_ascii=False,
                allow_nan=False,
            )
            in_tok = estimate_token_count(SYSTEM_PROMPT) + estimate_token_count(payload)
            out_tok = 0
            started = time.perf_counter()
            failure_cat: FailureCategory | None = None
            validated: AnalyzeResponse | None = None
            try:
                raw_text = provider.complete(SYSTEM_PROMPT, payload, max_tokens)
            except Exception:
                failure_cat = "provider_error"
            else:
                if isinstance(raw_text, str):
                    out_tok = estimate_token_count(raw_text)
                validated, failure_cat = _classify_response(provider.name, raw_text)

            elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
            latencies.append(elapsed_ms)
            total_input_tokens += in_tok
            total_output_tokens += out_tok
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
                    "input_tokens_est": in_tok,
                    "output_tokens_est": out_tok,
                    "bottleneck_count": len(validated.bottlenecks) if validated else 0,
                }
            )

        sorted_lat = sorted(latencies)
        total_cost_usd = (total_input_tokens / 1_000_000.0) * spec.input_per_1m_usd + (
            total_output_tokens / 1_000_000.0
        ) * spec.output_per_1m_usd
        cpvr_usd = round(total_cost_usd / valid_count, 6) if valid_count > 0 else None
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
                "input_tokens_est": total_input_tokens,
                "output_tokens_est": total_output_tokens,
                "estimated_cost_usd": round(total_cost_usd, 6),
                "cpvr_usd": cpvr_usd,
                "failure_breakdown": dict(sorted(failures.items())),
                "tasks": task_rows,
            }
        )

    return {
        "schema_version": "1.1",
        "task_count": len(tasks),
        "cost_estimation_basis": "utf8_4chars_per_token_approx",
        "pricing_source": "static_reference_table_not_live_billing",
        "providers": provider_reports,
    }


def detect_benchmark_regression(
    baseline: Mapping[str, Any],
    candidate: Mapping[str, Any],
    *,
    alpha: float = 0.05,
    latency_regression_ratio: float = 0.25,
    bootstrap_samples: int = 400,
    seed: int = 42,
) -> dict[str, Any]:
    """Detect statistically significant schema-validity drops or p95 latency regressions."""
    n1 = int(baseline["tasks_run"])
    x1 = int(baseline["schema_valid"])
    n2 = int(candidate["tasks_run"])
    x2 = int(candidate["schema_valid"])
    if n1 <= 0 or n2 <= 0:
        raise ValueError("baseline and candidate must each have tasks_run > 0")

    p1 = x1 / n1
    p2 = x2 / n2
    pooled = (x1 + x2) / (n1 + n2)
    se = math.sqrt(max(0.0, pooled * (1.0 - pooled) * (1.0 / n1 + 1.0 / n2)))
    if se > 0.0:
        z_stat = (p2 - p1) / se
        p_value = math.erfc(abs(z_stat) / math.sqrt(2.0))
    else:
        z_stat = 0.0
        p_value = 1.0

    schema_regressed = (p2 < p1) and (p_value < alpha)

    b_lats = [float(row["duration_ms"]) for row in baseline.get("tasks", [])]
    c_lats = [float(row["duration_ms"]) for row in candidate.get("tasks", [])]
    rng = random.Random(seed)
    deltas: list[float] = []
    if b_lats and c_lats:
        for _ in range(bootstrap_samples):
            sb = sorted(rng.choice(b_lats) for _ in range(len(b_lats)))
            sc = sorted(rng.choice(c_lats) for _ in range(len(c_lats)))
            deltas.append(_percentile(sc, 0.95) - _percentile(sb, 0.95))
        deltas.sort()
        ci_low = round(deltas[int(0.025 * len(deltas))], 2)
        ci_high = round(deltas[min(len(deltas) - 1, int(0.975 * len(deltas)))], 2)
        base_p95 = _percentile(sorted(b_lats), 0.95)
        cand_p95 = _percentile(sorted(c_lats), 0.95)
    else:
        base_p95 = float(baseline.get("p95_latency_ms", 0.0))
        cand_p95 = float(candidate.get("p95_latency_ms", 0.0))
        ci_low = round(cand_p95 - base_p95, 2)
        ci_high = ci_low

    latency_delta = round(cand_p95 - base_p95, 2)
    threshold_ms = max(10.0, base_p95 * latency_regression_ratio)
    latency_regressed = ci_low > threshold_ms

    reasons: list[str] = []
    if schema_regressed:
        reasons.append(
            f"schema validity dropped from {p1:.1%} to {p2:.1%} (z={z_stat:.2f}, p={p_value:.4f})"
        )
    if latency_regressed:
        reasons.append(
            f"p95 latency regressed by +{latency_delta}ms (95% CI [{ci_low}, {ci_high}]ms)"
        )

    return {
        "regressed": schema_regressed or latency_regressed,
        "schema_regressed": schema_regressed,
        "latency_regressed": latency_regressed,
        "schema_z_stat": round(z_stat, 4),
        "schema_p_value": round(p_value, 6),
        "baseline_p95_ms": base_p95,
        "candidate_p95_ms": cand_p95,
        "latency_delta_ms": latency_delta,
        "latency_ci95_ms": [ci_low, ci_high],
        "reasons": reasons,
    }


def render_benchmark_markdown(report: dict[str, Any]) -> str:
    """Render a fair, side-by-side Markdown comparison table for benchmark results."""
    lines = [
        "# Overdrive Multi-Provider Benchmark Report",
        "",
        f"- **Tasks per provider:** {report['task_count']}",
        "",
        "| Provider | Valid Rate | p50 (ms) | p95 (ms) | CPVR (USD) | Failures |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for row in report["providers"]:
        fail_str = (
            ", ".join(f"{k}:{v}" for k, v in row["failure_breakdown"].items())
            if row["failure_breakdown"]
            else "none"
        )
        cpvr = f"${row['cpvr_usd']:.6f}" if row.get("cpvr_usd") is not None else "n/a"
        lines.append(
            f"| `{row['provider']}` | {row['schema_valid']}/{row['tasks_run']} "
            f"({row['schema_valid_rate']:.0%}) | {row['p50_latency_ms']} | "
            f"{row['p95_latency_ms']} | {cpvr} | {fail_str} |"
        )
    lines.append("")
    lines.append(
        "> Note: CPVR uses static reference pricing and a ~4-byte/token UTF-8 approximation "
        "when providers omit usage counters; it is not live provider billing."
    )
    lines.append("")
    return "\n".join(lines)
