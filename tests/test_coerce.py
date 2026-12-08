"""A clamp must run before the crash it is meant to prevent."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.coerce import as_count, as_ratio, as_seconds  # noqa: E402

UNUSABLE = [None, "x", True, object(), float("inf"), float("nan"), float("-inf")]


@pytest.mark.parametrize("value", UNUSABLE)
def test_an_unusable_value_becomes_the_default(value) -> None:
    assert as_count(value, default=7, minimum=1) == 7
    assert as_seconds(value, default=2.5) == 2.5
    assert as_ratio(value, default=0.25) == 0.25


@pytest.mark.parametrize("value", UNUSABLE)
def test_the_guard_rails_start_with_an_unusable_setting(value) -> None:
    # Each of these used to raise before reaching its own clamp.
    from app.cache import ResponseCache
    from app.guard import CircuitBreaker
    from app.main import RateLimiter

    limiter = RateLimiter(value, value)
    assert limiter._limit >= 1 and limiter._window >= 0

    cache = ResponseCache(max_items=value, ttl=value, ttl_jitter=value)
    assert cache.max_items >= 1 and cache.ttl >= 0 and 0 <= cache.ttl_jitter <= 0.5

    breaker = CircuitBreaker(threshold=value, cooldown=value)
    assert breaker.threshold >= 1 and breaker.cooldown >= 1.0


def test_a_usable_value_is_kept_and_clipped() -> None:
    assert as_count(3, default=7, minimum=1) == 3
    assert as_count(0, default=7, minimum=1) == 1
    assert as_seconds(42, default=1.0) == 42.0
    assert as_ratio(5.0, maximum=0.5) == 0.5
