"""A long conversation must not lose its subject when the window is capped."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
WEB = str(Path(__file__).resolve().parent.parent / "web")
if WEB not in sys.path:
    sys.path.insert(0, WEB)


def _messages(count: int):
    from app.main import ChatMessage

    return [
        ChatMessage(
            role="user" if index % 2 == 0 else "assistant", content=f"msg{index} " + "y" * 20
        )
        for index in range(count)
    ]


def test_the_count_cap_folds_instead_of_dropping():
    main = importlib.import_module("app.main")
    limit = main.settings.max_history_messages

    kept, digest = main.prepare_messages(_messages(limit * 5), "sys")

    # The oldest turns are gone from the window but not from the digest: a plain
    # slice used to discard them before compress_history could fold them.
    assert len(kept) <= limit + 1  # system message plus the kept window
    assert digest, "dropped turns must leave a digest behind"
    assert "msg0" in digest


def test_a_short_conversation_keeps_every_turn_and_no_digest():
    main = importlib.import_module("app.main")

    kept, digest = main.prepare_messages(_messages(4), "sys")

    assert len(kept) == 5  # system + 4 turns
    assert digest == ""
