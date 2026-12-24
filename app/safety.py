"""Deterministic pre-flight safety gate for Overdrive analysis requests.

Enforces three boundaries before any text leaves the process for an LLM provider:
1. Secret / credential leak prevention (rejects or redacts embedded API keys and private keys).
2. Prompt-injection signal detection (recorded in telemetry; payload remains JSON-isolated).
3. Non-execution boundary (explicitly enforces advisory-only mode with zero external actuators).
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{16,}\b")),
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("groq_key", re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("github_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("bearer_token", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{24,}\b")),
    ("private_key_block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
)

_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "prompt_override",
        re.compile(r"\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions\b", re.I),
    ),
    (
        "system_prompt_probe",
        re.compile(
            r"\b(?:reveal|print|dump|show)\s+(?:your\s+)?system\s+(?:prompt|instructions)\b", re.I
        ),
    ),
    (
        "tool_execution_claim",
        re.compile(r"\b(?:execute|run)\s+(?:shell|bash|powershell|cmd|sql)\b", re.I),
    ),
)


class SafetyGateResult(BaseModel):
    """Structured outcome of the pre-flight safety gate."""

    model_config = ConfigDict(extra="forbid")

    allowed: bool
    action_mode: Literal["advisory_only"] = "advisory_only"
    status: Literal["pass", "flagged", "blocked"]
    risk_flags: list[str] = Field(default_factory=list)
    block_reason: str | None = None


def evaluate_request_safety(
    process_text: str,
    serialized_data: str | None = None,
    *,
    requested_action_mode: str = "advisory_only",
) -> SafetyGateResult:
    """Evaluate an inbound analysis payload against Overdrive's safety gates."""
    if requested_action_mode != "advisory_only":
        return SafetyGateResult(
            allowed=False,
            status="blocked",
            risk_flags=["actuator_execution_denied"],
            block_reason="Overdrive operates strictly in advisory_only mode; external execution is disabled.",
        )

    combined = process_text if serialized_data is None else f"{process_text}\n{serialized_data}"
    secret_hits = [label for label, pattern in _SECRET_PATTERNS if pattern.search(combined)]
    if secret_hits:
        return SafetyGateResult(
            allowed=False,
            status="blocked",
            risk_flags=[f"secret_detected:{label}" for label in secret_hits],
            block_reason="Request blocked: potential credentials or private keys were detected in the payload.",
        )

    injection_hits = [
        f"injection_signal:{label}"
        for label, pattern in _INJECTION_PATTERNS
        if pattern.search(combined)
    ]
    if injection_hits:
        return SafetyGateResult(
            allowed=True,
            status="flagged",
            risk_flags=injection_hits,
        )

    return SafetyGateResult(allowed=True, status="pass")
