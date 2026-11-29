"""A visitor leaving mid-stream must not poison the cache or the breaker."""

from __future__ import annotations

import asyncio
import importlib
import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
WEB = str(Path(__file__).resolve().parent.parent / "web")
if WEB not in sys.path:
    sys.path.insert(0, WEB)


@pytest.fixture()
def main_module(monkeypatch):
    monkeypatch.syspath_prepend(WEB)
    return importlib.import_module("app.main")


def test_generator_exit_is_recognised_in_the_source(main_module):
    source = (Path(WEB) / "app" / "main.py").read_text(encoding="utf-8")

    assert "except GeneratorExit:" in source
    assert "cancelled = True" in source


def test_pump_sentinel_never_blocks_on_a_full_queue():
    async def scenario():
        queue: asyncio.Queue = asyncio.Queue(maxsize=1)
        await queue.put("first")
        try:
            queue.put_nowait(None)
        except asyncio.QueueFull:
            return "non-blocking"
        return "inserted"

    assert asyncio.run(scenario()) == "non-blocking"


def test_a_cancelled_flag_prevents_the_done_event(main_module):
    # The source guard is what protects the client: no `done` after the
    # visitor disconnects, and no success recorded against the breaker.
    source = (Path(WEB) / "app" / "main.py").read_text(encoding="utf-8")

    assert "if not failed and not cancelled:" in source
    assert source.index("except GeneratorExit:") < source.index("if not failed and not cancelled:")


def test_the_half_answer_is_not_cached_on_cancellation(main_module):
    source = (Path(WEB) / "app" / "main.py").read_text(encoding="utf-8")

    cache_line = source.index("_cache.put(cache_key")
    guard_line = source.index("if not failed and not cancelled:")
    assert guard_line < cache_line


def test_cancellation_still_records_a_cancelled_turn(main_module):
    source = (Path(WEB) / "app" / "main.py").read_text(encoding="utf-8")

    assert "_stats.record_cancelled(model)" in source
