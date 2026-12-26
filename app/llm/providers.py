"""
Concrete LLM provider implementations.

Each provider wraps a different SDK but exposes the same .complete() API.
"""

from __future__ import annotations

import json

from app.config import Settings
from app.llm.base import LLMProvider


class AnthropicProvider(LLMProvider):
    """Anthropic Claude."""

    def __init__(self, settings: Settings) -> None:
        if not settings.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY required")
        from anthropic import Anthropic

        self._client = Anthropic(
            api_key=settings.anthropic_api_key,
            timeout=settings.provider_timeout_seconds,
            max_retries=0,
        )
        self._model = settings.llm_model or "claude-sonnet-4-20250514"

    @property
    def name(self) -> str:
        return f"anthropic:{self._model}"

    def complete(self, system: str, user: str, max_tokens: int) -> str:
        response = self._client.messages.create(
            model=self._model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        for block in response.content:
            text = getattr(block, "text", None)
            if isinstance(text, str):
                return text
        return ""


class OpenAIProvider(LLMProvider):
    """OpenAI GPT."""

    def __init__(self, settings: Settings) -> None:
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY required")
        from openai import OpenAI

        self._client = OpenAI(
            api_key=settings.openai_api_key,
            timeout=settings.provider_timeout_seconds,
            max_retries=0,
        )
        self._model = settings.llm_model or "gpt-4o-mini"

    @property
    def name(self) -> str:
        return f"openai:{self._model}"

    def complete(self, system: str, user: str, max_tokens: int) -> str:
        response = self._client.chat.completions.create(
            model=self._model,
            max_tokens=max_tokens,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        return response.choices[0].message.content or ""


class GoogleProvider(LLMProvider):
    """Google Gemini via the official google-genai SDK."""

    def __init__(self, settings: Settings) -> None:
        if not settings.google_api_key:
            raise ValueError("GOOGLE_API_KEY required")
        from google import genai

        self._client = genai.Client(
            api_key=settings.google_api_key,
            http_options={"timeout": int(settings.provider_timeout_seconds * 1000)},
        )
        self._model_name = settings.llm_model or "gemini-2.5-flash"

    @property
    def name(self) -> str:
        return f"google:{self._model_name}"

    def complete(self, system: str, user: str, max_tokens: int) -> str:
        from google.genai import types

        response = self._client.models.generate_content(
            model=self._model_name,
            contents=user,
            config=types.GenerateContentConfig(
                system_instruction=system,
                max_output_tokens=max_tokens,
            ),
        )
        return response.text or ""


class GroqProvider(LLMProvider):
    """Groq (fast inference: Llama, Mixtral, Gemma)."""

    def __init__(self, settings: Settings) -> None:
        if not settings.groq_api_key:
            raise ValueError("GROQ_API_KEY required")
        from groq import Groq

        self._client = Groq(
            api_key=settings.groq_api_key, timeout=settings.provider_timeout_seconds, max_retries=0
        )
        self._model = settings.llm_model or "llama-3.3-70b-versatile"

    @property
    def name(self) -> str:
        return f"groq:{self._model}"

    def complete(self, system: str, user: str, max_tokens: int) -> str:
        response = self._client.chat.completions.create(
            model=self._model,
            max_tokens=max_tokens,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        return response.choices[0].message.content or ""


class OllamaProvider(LLMProvider):
    """Local Ollama (no API key, runs on your machine)."""

    def __init__(self, settings: Settings) -> None:
        self._base_url = settings.ollama_base_url.rstrip("/")
        self._model = settings.llm_model or "llama3.1"
        self._timeout = settings.provider_timeout_seconds

    @property
    def name(self) -> str:
        return f"ollama:{self._model}"

    def complete(self, system: str, user: str, max_tokens: int) -> str:
        import httpx

        with httpx.Client(timeout=self._timeout) as client:
            response = client.post(
                f"{self._base_url}/api/chat",
                json={
                    "model": self._model,
                    "stream": False,
                    "options": {"num_predict": max_tokens},
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                },
            )
            response.raise_for_status()
            message = response.json().get("message", {})
        content = message.get("content", "") if isinstance(message, dict) else ""
        return content if isinstance(content, str) else ""


class DemoProvider(LLMProvider):
    """Deterministic local heuristic provider for zero-key end-to-end demos and testing.

    Clearly identifies itself as heuristic demo output rather than a live LLM.
    """

    def __init__(self, settings: Settings) -> None:
        self._model = settings.llm_model or "heuristic-v1"

    @property
    def name(self) -> str:
        return f"demo:{self._model}"

    def complete(self, system: str, user: str, max_tokens: int) -> str:
        _ = (system, max_tokens)
        try:
            payload = json.loads(user)
            process_text = str(payload.get("process_description", "")).lower()
            process_data = payload.get("process_data") or {}
        except (ValueError, TypeError):
            process_text = user.lower()
            process_data = {}

        candidates: list[dict[str, object]] = []
        rules: list[tuple[tuple[str, ...], dict[str, object]]] = [
            (
                ("batch", "nightly", "hourly", "weekly", "periodic"),
                {
                    "name": "Batch synchronization latency",
                    "severity": "high",
                    "root_cause": "Periodic batch handoffs accumulate stale state and queuing delay between stages.",
                    "fix": "Replace coarse batch windows with event-driven incremental updates on high-churn records.",
                    "roi_estimate": "Requires measurement",
                    "confidence": 0.78,
                },
            ),
            (
                ("manual", "approval", "paper", "copy", "copies", "jira", "sign-off"),
                {
                    "name": "Manual handoff and approval queue",
                    "severity": "high",
                    "root_cause": "Human-in-the-loop data re-entry or ticket sign-off introduces waiting time and transcription errors.",
                    "fix": "Automate structured pre-checks and restrict manual sign-off to exception thresholds.",
                    "roi_estimate": "Requires measurement",
                    "confidence": 0.75,
                },
            ),
            (
                ("sequential", "single", "shared", "station", "qa", "inspection", "escalat"),
                {
                    "name": "Single-stage capacity contention",
                    "severity": "medium",
                    "root_cause": "Work converges onto a constrained shared resource or serialized verification stage.",
                    "fix": "Parallelize independent verification jobs and balance load across dedicated capacity pools.",
                    "roi_estimate": "Requires measurement",
                    "confidence": 0.71,
                },
            ),
            (
                ("flaky", "rework", "stockout", "retry", "error", "fail", "weekend", "stall"),
                {
                    "name": "Rework and failure-recovery drag",
                    "severity": "medium",
                    "root_cause": "Upstream defects and unmitigated failure rates force repeated cycles through downstream stages.",
                    "fix": "Instrument failure root causes at intake and quarantine flaky checks or stale state early.",
                    "roi_estimate": "Requires measurement",
                    "confidence": 0.68,
                },
            ),
        ]

        for keywords, template in rules:
            if any(word in process_text for word in keywords):
                candidates.append(dict(template))

        fallbacks = [
            {
                "name": "Stage handoff visibility gap",
                "severity": "medium",
                "root_cause": "End-to-end queue wait times between stages are not continuously measured.",
                "fix": "Emit timestamped stage-entry and stage-exit telemetry to isolate the longest wait interval.",
                "roi_estimate": "Requires measurement",
                "confidence": 0.62,
            },
            {
                "name": "Unbounded work-in-progress accumulation",
                "severity": "medium",
                "root_cause": "Upstream intake continues without backpressure when downstream processing saturates.",
                "fix": "Apply explicit WIP limits and triage rules to protect high-priority throughput.",
                "roi_estimate": "Requires measurement",
                "confidence": 0.59,
            },
            {
                "name": "Standardized exception handling missing",
                "severity": "low",
                "root_cause": "Edge cases follow ad-hoc escalation paths instead of documented runbooks.",
                "fix": "Document top recurring exception classes and automate diagnostic collection before escalation.",
                "roi_estimate": "Requires measurement",
                "confidence": 0.55,
            },
        ]
        for fallback in fallbacks:
            if len(candidates) >= 3:
                break
            candidates.append(dict(fallback))

        ranked = [{"rank": idx, **item} for idx, item in enumerate(candidates[:5], start=1)]
        metric_note = (
            f" incorporating {len(process_data)} structured telemetry field(s)"
            if isinstance(process_data, dict) and process_data
            else ""
        )
        return json.dumps(
            {
                "bottlenecks": ranked,
                "summary": (
                    "[Simulated demo mode — no LLM called] "
                    f"Deterministic heuristic analysis identified {len(ranked)} candidate "
                    f"operational bottlenecks{metric_note}. Treat all items as simulated "
                    "hypotheses to validate with live operational metrics; configure a live LLM "
                    "provider for real model synthesis."
                ),
            },
            ensure_ascii=False,
        )
