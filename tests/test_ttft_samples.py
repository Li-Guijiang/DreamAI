"""Time-to-first-token is an average over valid samples only."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.stats import UsageStats  # noqa: E402


def _snapshot(**kwargs):
    stats = UsageStats(started_at=0.0)
    stats.record_turn("m", **kwargs)
    return stats.snapshot()


def test_the_average_ignores_a_missing_sample():
    # A turn that never streamed a token has ttft 0; averaging that in would
    # report a latency no visitor ever experienced.
    assert _snapshot(ttft=0.0)["avgTtft"] == 0.0
    assert _snapshot(ttft=0.0)["ttftSamples"] == 0


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf"), -3.0])
def test_a_broken_sample_is_not_counted(value):
    snapshot = _snapshot(ttft=value)

    assert snapshot["ttftSamples"] == 0
    assert snapshot["avgTtft"] == 0.0
    assert snapshot["ttftMax"] == 0.0


def test_valid_samples_are_averaged():
    stats = UsageStats(started_at=0.0)
    stats.record_turn("m", ttft=0.5)
    stats.record_turn("m", ttft=1.5)

    snapshot = stats.snapshot()

    assert snapshot["ttftSamples"] == 2
    assert snapshot["avgTtft"] == pytest.approx(1.0, abs=0.01)
    assert snapshot["ttftMax"] == pytest.approx(1.5, abs=0.01)


def test_a_failed_turn_still_counts_as_traffic():
    # A failure is a request the operator served; hiding it makes the error rate
    # look better than it is.
    snapshot = _snapshot(failed=True)

    assert snapshot["requests"] == 1
    assert snapshot["failures"] == 1
