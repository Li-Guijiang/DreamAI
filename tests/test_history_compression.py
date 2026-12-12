"""History compression keeps the tail and folds the rest without losing the subject."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.quality import compress_history  # noqa: E402


def messages(count: int) -> list[dict[str, str]]:
    return [
        {"role": "user" if i % 2 == 0 else "assistant", "content": f"第{i}轮问题与回答"}
        for i in range(count)
    ]


def test_a_short_history_is_left_alone():
    kept, digest = compress_history(messages(4), max_chars=10000)

    assert kept == messages(4)
    assert digest == ""


def test_a_long_history_keeps_only_the_tail():
    kept, digest = compress_history(messages(20), max_chars=10, keep_turns=4)

    assert len(kept) == 4
    assert kept[-1]["content"] == "第19轮问题与回答"
    assert digest


def test_a_small_character_budget_folds_the_head():
    # With ten messages and room for six, the older four must be folded even
    # though the retained tail is still six messages.
    kept, digest = compress_history(messages(10), max_chars=10, keep_turns=6)

    assert len(kept) == 6
    assert kept[-1]["content"] == "第9轮问题与回答"
    assert digest


def test_a_digest_never_contains_a_control_character():
    _kept, digest = compress_history(messages(20), max_chars=100)

    assert all(ord(char) >= 32 for char in digest)


def test_an_empty_history_produces_no_digest():
    assert compress_history([], max_chars=100) == ([], "")


@pytest.mark.parametrize("max_chars", [0, -1, 3.5, None])
def test_a_broken_budget_does_not_crash(max_chars):
    kept, digest = compress_history(messages(10), max_chars=max_chars)

    assert isinstance(kept, list)
    assert isinstance(digest, str)


def test_zero_kept_turns_folds_everything_with_a_bounded_digest():
    kept, digest = compress_history(messages(10), max_chars=10000, keep_turns=0)

    assert kept == []
    assert 0 < len(digest) <= 600
