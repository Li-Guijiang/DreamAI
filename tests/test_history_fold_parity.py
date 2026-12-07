"""Neither surface may discard a turn without leaving a digest behind."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))
sys.path.insert(0, str(ROOT))

from dream_ai.quality import compress_history as local_compress  # noqa: E402


def _turns(count: int):
    from app.main import ChatMessage

    return [
        ChatMessage(
            role="user" if index % 2 == 0 else "assistant", content=f"msg{index} " + "y" * 30
        )
        for index in range(count)
    ]


def test_no_turn_is_lost_without_a_digest():
    main = importlib.import_module("app.main")
    limit = main.settings.max_history_messages
    messages = _turns(limit * 4)

    kept, web_digest = main.prepare_messages(messages, "sys")
    kept_turns = [m for m in kept if m["role"] != "system"]

    # The web caps by count, so anything beyond the window must be in the digest.
    assert len(kept_turns) < len(messages)
    assert "msg0" in web_digest

    # The SDK folds by character budget; with a generous budget it keeps
    # everything and nothing needs a digest.
    chat = [{"role": m.role, "content": m.content} for m in messages]
    tail, sdk_digest = local_compress(chat, 10_000, keep_turns=6)
    assert len(tail) == len(chat)
    assert sdk_digest == ""

    # With a tight budget it must fold, and say so.
    tight_tail, tight_digest = local_compress(chat, 200, keep_turns=6)
    assert len(tight_tail) <= len(chat)
    assert tight_digest, "a budget that drops turns must produce a digest"
