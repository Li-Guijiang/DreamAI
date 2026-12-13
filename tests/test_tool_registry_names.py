"""A tool name that cannot be spelled is a tool nobody can call."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dream_ai.exceptions import ToolError  # noqa: E402
from dream_ai.tools.base import Tool  # noqa: E402
from dream_ai.tools.registry import MAX_TOOL_NAME_CHARS, ToolRegistry  # noqa: E402


class Fake(Tool):
    def __init__(self, name: object = "fake") -> None:
        self._name = name

    @property
    def name(self) -> str:
        return self._name  # type: ignore[return-value]

    @property
    def description(self) -> str:
        return "test tool"

    @property
    def parameters(self) -> dict:
        return {"type": "object", "properties": {}}

    def run(self, **kwargs):
        return "ok"


@pytest.mark.parametrize("name", ["", "   ", "has space", "\tfoo", None, 0, 3.5, [], {}])
def test_an_unspellable_name_is_refused(name):
    with pytest.raises(ToolError):
        ToolRegistry().register(Fake(name))


def test_a_control_character_is_refused():
    with pytest.raises(ToolError):
        ToolRegistry().register(Fake("tool\x00name"))


def test_an_overlong_name_is_refused():
    with pytest.raises(ToolError):
        ToolRegistry().register(Fake("t" * (MAX_TOOL_NAME_CHARS + 1)))


def test_a_duplicate_name_is_refused():
    registry = ToolRegistry()
    registry.register(Fake("clock"))

    with pytest.raises(ToolError):
        registry.register(Fake("clock"))


def test_names_are_sorted_and_lookup_works():
    registry = ToolRegistry()
    registry.register(Fake("zeta"))
    registry.register(Fake("alpha"))

    assert registry.names() == ["alpha", "zeta"]
    assert registry.get("alpha") is not None
    with pytest.raises(ToolError):
        registry.get("missing")
