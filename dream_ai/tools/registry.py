"""Tool registry that maps tool names to :class:`Tool` instances."""

from __future__ import annotations

from typing import Any

from ..exceptions import ToolError
from .base import Tool

#: Long enough for any real tool name, short enough to stay readable in a schema.
MAX_TOOL_NAME_CHARS = 64


class ToolRegistry:
    """Register, list, look up, and execute tools by name."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        # A name the caller can never spell is a dead tool: the parser rejects a
        # blank name and trims whitespace, so an empty or spaced name would be
        # registered and then be unreachable by any model reply.
        name = tool.name
        if not isinstance(name, str) or not name.strip():
            raise ToolError("Tool name must be a non-empty string.")
        if any(character.isspace() for character in name):
            raise ToolError(f"Tool name must not contain whitespace: {name!r}")
        if len(name) > MAX_TOOL_NAME_CHARS:
            raise ToolError(f"Tool name is longer than {MAX_TOOL_NAME_CHARS} characters.")
        if name != name.strip() or any(ord(c) < 32 or ord(c) == 127 for c in name):
            raise ToolError(f"Tool name has control or padding characters: {name!r}")
        if name in self._tools:
            raise ToolError(f"Tool already registered: {name!r}")
        self._tools[name] = tool

    def names(self) -> list[str]:
        return sorted(self._tools)

    def get(self, name: str) -> Tool:
        try:
            return self._tools[name]
        except KeyError as exc:
            raise ToolError(f"Unknown tool: {name!r}") from exc

    def schemas(self) -> list[dict[str, Any]]:
        """Serializable metadata for every registered tool."""
        return [tool.to_schema() for tool in self._tools.values()]

    def execute(self, name: str, **kwargs: Any) -> str:
        tool = self.get(name)
        try:
            return tool.run(**kwargs)
        except ToolError:
            raise
        except Exception as exc:  # normalize unexpected tool failures
            raise ToolError(f"Tool {name!r} failed: {exc}") from exc
