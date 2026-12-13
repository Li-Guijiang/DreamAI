"""A live region that grows per token must be marked busy while it streams."""

from __future__ import annotations

import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "web" / "web"


def source(name: str) -> str:
    return (SITE / name).read_text(encoding="utf-8")


def test_the_conversation_log_is_a_live_region():
    page = source("index.html")

    assert re.search(r'id="chat"[^>]*aria-live="polite"', page)


def test_the_log_is_marked_busy_while_streaming():
    script = source("assets/js/app.js")
    block = re.search(r"function setStreaming\(on\) \{(.*?)\n  \}", script, re.S)

    assert block, "setStreaming was renamed; update this contract"
    body = block.group(1)
    assert 'setAttribute("aria-busy"' in body
    assert "$(\"#chat\")" in body


def test_transient_messages_are_assertive():
    page = source("index.html")

    assert re.search(r'id="toasts"[^>]*aria-live="assertive"', page)
