"""The stream repair must close a fence with its own delimiter."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
WEB = str(Path(__file__).resolve().parent.parent / "web")


@pytest.fixture()
def main_source():
    return (Path(WEB) / "app" / "main.py").read_text(encoding="utf-8")


def test_the_stream_uses_the_open_fence_marker(main_source):
    assert "pending_fence = open_fence_marker(" in main_source
    assert 'patch = "\\n" + pending_fence' in main_source
    assert '"\\n```"' not in main_source


def test_the_marker_function_distinguishes_fence_lengths():
    import sys

    sys.path.insert(0, WEB)
    from app.quality import open_fence_marker

    assert open_fence_marker("````python\nx = 1\n") == "````"
    assert open_fence_marker("```py\nx = 1\n") == "```"
    assert open_fence_marker("````a\n```\n") == "````"
