"""SSE frames must be valid strict JSON even when an upstream number is broken."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.main import sse  # noqa: E402


def _payload(frame: bytes) -> dict:
    body = frame.decode("utf-8")
    assert body.startswith("event: ")
    return json.loads(body.split("data: ", 1)[1].split("\n\n", 1)[0])


def test_non_finite_numbers_become_null():
    frame = sse(
        "done",
        {
            "cost": {"usd": float("nan")},
            "usage": {"total": float("inf")},
            "nested": [1, float("-inf")],
            "kept": 7,
        },
    )

    assert _payload(frame) == {
        "cost": {"usd": None},
        "usage": {"total": None},
        "nested": [1, None],
        "kept": 7,
    }


def test_an_ordinary_frame_is_unchanged():
    assert _payload(sse("delta", {"t": "你好"})) == {"t": "你好"}


def test_an_unsupported_value_cannot_break_the_frame():
    # json.dumps raises TypeError on bytes; that used to escape sse() and take
    # the whole reply down mid-stream.
    import json

    from app.main import sse

    frame = sse("delta", {"t": b"raw bytes", "n": {1, 2}, "o": object()})
    body = json.loads(frame.decode().split("data: ", 1)[1])

    assert body["t"] == "raw bytes"
    assert sorted(body["n"]) == [1, 2]
    assert body["o"] == "<object>"
    assert "0x" not in frame.decode()
