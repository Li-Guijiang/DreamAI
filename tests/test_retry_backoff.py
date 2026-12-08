"""Retry backoff: bounded, jittered, and never negative."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.llm import retry_delay  # noqa: E402


def test_the_ceiling_grows_with_the_attempt():
    # Each attempt adds a whole ``delay`` to the base, so the ceiling is
    # linear in the attempt number even though jitter moves the value around.
    for attempt in range(1, 5):
        ceiling = max(retry_delay(0.6, attempt) for _ in range(20))
        assert ceiling <= 0.6 * attempt
        assert ceiling > 0.6 * (attempt - 1) * 0.5


def test_the_jitter_stays_within_half_to_all_of_the_base():
    # Equal jitter: never immediate, never more than the base.
    for attempt in range(1, 6):
        for _ in range(50):
            wait = retry_delay(0.6, attempt)
            assert 0.3 * attempt <= wait <= 0.6 * attempt


@pytest.mark.parametrize("delay", [0.0, -1.0, float("nan"), float("inf")])
def test_a_broken_delay_never_produces_an_infinite_sleep(delay):
    wait = retry_delay(delay, 3)

    assert 0.0 <= wait < 1e6


def test_an_attempt_below_one_still_waits():
    # A zero attempt index would otherwise multiply the base to nothing.
    assert retry_delay(0.6, 0) > 0


def test_the_wait_has_a_ceiling():
    from app.llm import MAX_RETRY_DELAY

    # A long retry chain used to grow without bound and read as a hung request.
    for attempt in (10, 50, 200):
        assert retry_delay(0.6, attempt) <= MAX_RETRY_DELAY


def test_the_attempt_count_is_bounded_at_both_ends():
    import asyncio

    from app.llm import MAX_ATTEMPTS, LLMError, stream_with_retry

    calls = []

    async def always_fails():
        calls.append(1)
        raise LLMError("upstream down", status_code=503)
        yield ("content", "never")  # pragma: no cover - keeps the generator type

    async def run():
        with pytest.raises(LLMError):
            async for _item in stream_with_retry(always_fails, attempts=50, delay=0.0):
                pass

    asyncio.run(run())
    assert len(calls) == MAX_ATTEMPTS
