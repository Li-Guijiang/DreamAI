"""The frontend has one abort slot; a finished flow must not clear another's.

``state.abort`` holds the controller for whichever flow is running. When two
flows can overlap, an unconditional ``state.abort = null`` in the first one's
``finally`` would unhook the second one's 停止 button. The browser code has no
unit-test harness, so this checks the source contract directly.
"""

from __future__ import annotations

import re
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "web" / "web" / "assets" / "js" / "app.js"


def test_every_release_of_the_abort_slot_is_guarded() -> None:
    source = APP.read_text(encoding="utf-8")

    releases = [line for line in source.splitlines() if "state.abort = null" in line]

    assert releases, "app.js no longer clears the abort slot; update this check"
    unguarded = [line.strip() for line in releases if "state.abort === controller" not in line]
    assert not unguarded, f"unguarded release: {unguarded}"


def test_every_controller_is_stored_in_the_shared_slot() -> None:
    source = APP.read_text(encoding="utf-8")

    created = len(re.findall(r"new AbortController\(\)", source))
    stored = len(re.findall(r"state\.abort = controller;", source))

    # Each flow that creates a controller must publish it, or the 停止 button
    # cannot reach it.
    assert created == stored
