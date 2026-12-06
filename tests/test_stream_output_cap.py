"""A runaway upstream must not grow one reply without bound."""

from __future__ import annotations

import dataclasses
import importlib
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
WEB = str(Path(__file__).resolve().parent.parent / "web")
if WEB not in sys.path:
    sys.path.insert(0, WEB)


def _client(monkeypatch, chunk: str):
    main = importlib.import_module("app.main")
    monkeypatch.setattr(
        main, "settings", dataclasses.replace(main.settings, free_api_key="test-key")
    )
    main._breaker.reset()
    main._cache.clear()
    main.limiter._hits.clear()

    async def fake_stream(*args, **kwargs):  # noqa: ANN002, ANN003
        while True:
            yield "content", chunk

    monkeypatch.setattr(main.llm, "stream_completion", fake_stream)
    from fastapi.testclient import TestClient

    return main, TestClient(main.app)


def _events(response) -> list[tuple[str, dict]]:  # noqa: ANN001
    """Parse ``event: name`` / ``data: {...}`` pairs from the SSE body."""
    events = []
    name = ""
    for line in response.text.splitlines():
        if line.startswith("event: "):
            name = line[7:].strip()
            continue
        if not line.startswith("data: "):
            continue
        events.append((name, json.loads(line[6:])))
        name = ""
    return events


def test_the_reply_stops_at_the_character_ceiling(monkeypatch):
    main, client = _client(monkeypatch, "x" * 10_000)

    response = client.post(
        "/api/chat",
        json={"messages": [{"role": "user", "content": "写一篇很长的文章"}]},
    )

    text = "".join(
        payload.get("t", "") for name, payload in _events(response) if name == "delta"
    )
    # One chunk past the ceiling is allowed, but never an unbounded stream.
    assert len(text) <= main.MAX_REPLY_CHARS + 10_000
    assert len(text) >= main.MAX_REPLY_CHARS

    done = [payload for name, payload in _events(response) if name == "done"]
    assert done, "the stream must still close with a done event"
    assert done[-1].get("truncated") is True
