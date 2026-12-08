"""The order of the history pipeline decides what the model sees.

``prepare_messages`` is fed a history that main.py has already trimmed and
deduped. Getting the order wrong is silent: the reply still arrives, just with
the wrong content in it.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.main import ChatMessage, prepare_messages  # noqa: E402
from app.quality import dedupe_messages  # noqa: E402


def test_a_duplicate_turn_is_sent_once_after_trimming():
    # Trimming happens first: an over-long paste becomes two identical short
    # messages, which is exactly the shape a client retry produces.
    long_text = "日志第一行\n" + ("x" * 40 + "\n") * 400 + "日志最后一行"
    trimmed = [
        ChatMessage(role="user", content=long_text),
        ChatMessage(role="user", content=long_text),
    ]
    history = dedupe_messages([{"role": m.role, "content": m.content} for m in trimmed])

    assert len(history) == 1

    kept, _digest = prepare_messages(
        [ChatMessage(role=m["role"], content=m["content"]) for m in history], "sys"
    )

    assert [m["role"] for m in kept] == ["system", "user"]


def test_the_system_message_is_first_and_alone():
    kept, _digest = prepare_messages([ChatMessage(role="user", content="你好")], "你是 Dream AI")

    assert kept[0] == {"role": "system", "content": "你是 Dream AI"}
    assert sum(1 for m in kept if m["role"] == "system") == 1


def test_a_trailing_assistant_turn_is_dropped_from_the_front():
    # A chat must start with a user turn; a dangling assistant message would make
    # the upstream reject the whole request.
    history = [
        ChatMessage(role="assistant", content="我上一条回答"),
        ChatMessage(role="user", content="继续"),
    ]

    kept, _digest = prepare_messages(history, "sys")

    assert [m["role"] for m in kept] == ["system", "user"]
    assert kept[1]["content"] == "继续"
