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
