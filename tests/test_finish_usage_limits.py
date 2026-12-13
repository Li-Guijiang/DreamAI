"""Finish reasons and usage counts come from providers: treat them as untrusted."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dream_ai.finish import is_truncated, normalise_finish  # noqa: E402
from dream_ai.usage import MAX_TRACKED_MODELS, OTHER_MODEL, SessionUsage  # noqa: E402

ODD = [None, "", "  ", 0, -1, 3.5, float("nan"), float("inf"), True, [], {}, "x"]


@pytest.mark.parametrize("reason", ODD + ["stop", "length", "content_filter", "tool_calls", "STOP"])
def test_normalise_finish_returns_a_reason_or_none(reason):
    result = normalise_finish(reason)

    assert result is None or isinstance(result, str)


def test_known_reasons_map_to_canonical_names():
    assert normalise_finish("stop") == "stop"
    assert normalise_finish("STOP") == "stop"
    assert normalise_finish("length") == "length"


@pytest.mark.parametrize("reason", ODD)
def test_is_truncated_is_a_bool(reason):
    assert isinstance(is_truncated(reason), bool)


def test_a_measured_turn_is_counted_and_priced():
    usage = SessionUsage()

    usage.record("gpt-4o-mini", {"prompt_tokens": 100, "completion_tokens": 50}, finish="stop")

    snapshot = usage.snapshot()
    assert snapshot["turns"] == 1
    assert snapshot["promptTokens"] == 100
    assert snapshot["completionTokens"] == 50


def test_a_turn_without_counts_is_marked_unmeasured():
    usage = SessionUsage()

    usage.record("gpt-4o-mini", None, finish="stop")

    assert usage.unmeasured == 1
    assert usage.known_cost is False


@pytest.mark.parametrize("value", ODD)
def test_odd_counts_never_produce_a_negative_total(value):
    usage = SessionUsage()

    usage.record("gpt-4o-mini", {"prompt_tokens": value, "completion_tokens": value}, finish="stop")

    snapshot = usage.snapshot()
    assert snapshot["promptTokens"] >= 0
    assert snapshot["completionTokens"] >= 0


def test_the_model_table_is_capped():
    usage = SessionUsage()

    for index in range(MAX_TRACKED_MODELS + 5):
        usage.record(f"model-{index}", {"prompt_tokens": 1, "completion_tokens": 1})

    assert OTHER_MODEL in usage.models
    assert len(usage.models) <= MAX_TRACKED_MODELS
