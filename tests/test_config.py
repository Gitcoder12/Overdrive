"""Config tests for Overdrive."""

from __future__ import annotations

import pytest

from app.config import Settings


def test_default_provider() -> None:
    """Default provider is anthropic."""
    settings = Settings()
    assert settings.llm_provider == "anthropic"


def test_default_max_tokens() -> None:
    """Default max_tokens is 2000."""
    settings = Settings()
    assert settings.max_tokens == 2000


def test_ollama_default_url() -> None:
    """Ollama default URL is correct."""
    settings = Settings()
    assert settings.ollama_base_url == "http://localhost:11434"


def test_api_keys_optional() -> None:
    """All provider API keys can be None."""
    settings = Settings()
    assert settings.anthropic_api_key is None
    assert settings.openai_api_key is None
    assert settings.google_api_key is None
    assert settings.groq_api_key is None



@pytest.mark.parametrize(
    "url",
    [
        "file:///tmp/ollama",
        "not-a-url",
        "http://user:password@localhost:11434",
        "http://localhost:11434?token=secret",
        "http://localhost:11434#fragment",
    ],
)
def test_ollama_base_url_rejects_unsafe_or_invalid_urls(url: str) -> None:
    with pytest.raises(ValueError, match="OLLAMA_BASE_URL"):
        Settings(ollama_base_url=url)


def test_ollama_base_url_accepts_local_and_https_endpoints() -> None:
    assert Settings(ollama_base_url="http://localhost:11434").ollama_base_url == (
        "http://localhost:11434"
    )
    assert Settings(ollama_base_url="https://ollama.example.com/api").ollama_base_url == (
        "https://ollama.example.com/api"
    )


def test_llm_provider_is_normalized() -> None:
    """Whitespace and casing do not make a valid provider unrecognizable."""
    settings = Settings(llm_provider="  AnThRoPiC  ")
    assert settings.llm_provider == "anthropic"


def test_llm_provider_rejects_blank_value() -> None:
    """An empty provider setting fails during configuration validation."""
    with pytest.raises(ValueError, match="LLM_PROVIDER must not be empty"):
        Settings(llm_provider="   ")
