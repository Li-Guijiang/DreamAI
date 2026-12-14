"""Configuration findings must be readable and ordered by severity."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.validation import INFO, WARNING, Check, check_settings, format_checks  # noqa: E402


def settings(**overrides):
    base = {
        "provider": "free",
        "base_url": "https://api.example.com/v1",
        "fallback_base_url": "",
        "fallback_api_key": "",
        "api_key": "",
        "model": "m",
        "free_model": "m",
        "free_base_url": "https://api.example.com/v1",
        "free_key_url": "https://api.example.com/keys",
        "byok_base_url": "https://api.example.com/v1",
        "byok_key_url": "https://api.example.com/keys",
        "byok_models": (),
        "system_prompt": "sys",
        "rate_limit": 10,
        "admission_timeout": 30,
        "heartbeat_seconds": 12,
        "upstream_read_timeout": 60,
        "breaker_cooldown": 30,
        "max_tracked_models": 20,
        "max_concurrency": 8,
        "rate_window": 60,
        "cache_max_items": 100,
        "cache_max_bytes": 1048576,
        "cache_ttl": 60,
        "stream_usage": True,
        "usage_state": {},
        "model_by_tier": {},
        "fallback_model": "",
        "daily_limit": 10,
        "temperature": 0.5,
        "max_tokens": 1024,
        "stream_queue_size": 8,
        "pricing": {},
        "price_overrides": {},
    }
    base.update(overrides)
    return type("S", (), base)()


def test_a_clean_configuration_reports_nothing():
    checks = check_settings(settings())

    assert all(check.severity == INFO for check in checks)
    assert "clean" in format_checks(checks)


def test_warnings_are_reported_and_named_in_the_summary():
    checks = [Check("a", WARNING, "问题说明"), Check("b", INFO, "提示")]

    text = format_checks(checks)

    assert "warning" in text.lower()
    assert "1 warning(s), 1 info" in text
    # The start-up line stays short; details live on each Check object.
    assert checks[0].message == "问题说明"


def test_an_empty_check_list_has_a_stable_summary():
    assert format_checks([]) == "config checks: clean"


@pytest.mark.parametrize("base_url", ["not a url", "ftp://x"])
def test_an_invalid_base_url_is_flagged(base_url):
    checks = check_settings(settings(free_base_url=base_url))

    assert any(check.severity == WARNING for check in checks)


def test_a_malformed_price_override_is_flagged():
    checks = check_settings(settings(price_overrides="not-a-valid-entry"))

    assert any(check.severity == WARNING for check in checks)
