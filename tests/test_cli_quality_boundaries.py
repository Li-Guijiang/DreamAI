"""The CLI quality helpers mirror the web service; their boundaries must too."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dream_ai.quality import (  # noqa: E402
    TIER_LIGHT,
    build_digest,
    classify_tier,
    close_fences,
    dedupe_messages,
    dedupe_sentences,
    looks_empty,
    needs_context,
)

ODD = [None, 0, -1, 3.5, float("nan"), True, [], {}, "x", "a\nb", "\x00"]


@pytest.mark.parametrize("value", ODD)
def test_text_helpers_accept_anything(value):
    assert isinstance(close_fences(value), str)
    assert isinstance(dedupe_sentences(value), str)
    assert isinstance(looks_empty(value), bool)
    assert isinstance(classify_tier(value), str)
    assert isinstance(needs_context(value), bool)


@pytest.mark.parametrize("value", ODD)
def test_container_helpers_accept_anything(value):
    assert isinstance(build_digest(value), str)
    assert isinstance(dedupe_messages(value), list)


def test_an_empty_classification_is_light():
    assert classify_tier("") == TIER_LIGHT
    assert classify_tier(None) == TIER_LIGHT


def test_a_broken_history_entry_is_skipped_not_raised():
    messages = [{"role": "user", "content": "甲"}, 0, {"role": "assistant", "content": "乙"}]

    result = dedupe_messages(messages)

    assert len(result) == 2


def test_a_broken_history_entry_does_not_break_the_digest():
    digest = build_digest([{"role": "user", "content": "甲"}, None, "x"])

    assert "甲" in digest
    assert "None" not in digest


def test_a_fence_still_closes_for_valid_text():
    assert close_fences("```python\nprint(1)").rstrip().endswith("```")
