"""Both surfaces must collapse a repeated turn the same way."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))

pytest.importorskip("fastapi", reason="web dependencies are not installed")

from app.quality import dedupe_messages as web_dedupe  # noqa: E402

from dream_ai.quality import dedupe_messages as sdk_dedupe  # noqa: E402

CORPUS = [
    [],
    [{"role": "user", "content": "a"}],
    [{"role": "user", "content": "a"}, {"role": "user", "content": "a"}],
    [
        {"role": "user", "content": "a"},
        {"role": "assistant", "content": "b"},
        {"role": "user", "content": "a"},
    ],
    [
        {"role": "user", "content": "a"},
        {"role": "user", "content": "a"},
        {"role": "user", "content": "a"},
        {"role": "assistant", "content": "b"},
    ],
    [
        {"role": "user", "content": ""},
        {"role": "user", "content": ""},
    ],
    [
        {"role": "user", "content": "a"},
        {"role": "assistant", "content": "a"},
    ],
]


@pytest.mark.parametrize("messages", CORPUS)
def test_the_two_implementations_agree(messages):
    assert web_dedupe(messages) == sdk_dedupe(messages)


@pytest.mark.parametrize(
    "messages",
    [
        [{"role": "user", "content": "a"}, {"role": "user", "content": "a"}],
        [
            {"role": "user", "content": ""},
            {"role": "user", "content": ""},
        ],
    ],
)
def test_a_run_of_identical_turns_collapses_to_one(messages):
    for dedupe in (web_dedupe, sdk_dedupe):
        assert len(dedupe(messages)) == 1


def test_a_same_text_under_a_different_role_is_kept():
    messages = [
        {"role": "user", "content": "a"},
        {"role": "assistant", "content": "a"},
    ]

    for dedupe in (web_dedupe, sdk_dedupe):
        assert dedupe(messages) == messages
