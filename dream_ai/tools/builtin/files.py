"""Sandboxed file read/write tools confined to a workspace directory.

Paths are always resolved against the configured workspace root. Absolute paths
and any path that escapes the sandbox (``..`` traversal) are rejected. Writing
is marked ``requires_confirmation`` so the agent core can ask the user before
changing files.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ...exceptions import ToolError
from ..base import Tool

_MAX_READ_CHARS = 2000

# A model can emit a very long string in one tool call. Without a ceiling a
# single write can fill the disk; with one, the tool returns a clear error.
_MAX_WRITE_CHARS = 1_000_000

#: Windows reserves these for devices; ``open("CON")`` writes to the console
#: instead of a file in the workspace, which is not what "write a file" means.
_RESERVED_DEVICE_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)

#: Longest single path component most filesystems accept.
_MAX_NAME_CHARS = 255


class _SandboxedFileTool(Tool):
    """Shared sandbox resolution for file tools."""

    def __init__(self, root: Path) -> None:
        self._root = root.resolve()

    def _resolve(self, path: str | None) -> Path:
        if not path or not str(path).strip():
            raise ToolError(f"{self.name} requires a non-empty 'path' argument.")

        text = str(path).strip()
        # A NUL (or any control character) makes open() raise an opaque error,
        # and on Windows a reserved device name such as CON does not create a
        # file at all: it redirects to the console. Both are refused here, where
        # the reason can be explained.
        if any(ord(character) < 32 or ord(character) == 127 for character in text):
            raise ToolError("Path must not contain control characters.")
        segments = [part for part in text.replace("\\", "/").split("/") if part not in ("", ".")]
        for segment in segments:
            if segment.upper().split(".")[0] in _RESERVED_DEVICE_NAMES:
                raise ToolError(f"Reserved device name cannot be used as a file: {segment!r}")
            if len(segment) > _MAX_NAME_CHARS:
                raise ToolError(
                    f"Path segment is longer than {_MAX_NAME_CHARS} characters: {segment[:20]!r}..."
                )

        candidate = Path(text)
        if candidate.is_absolute():
            raise ToolError("Absolute paths are not allowed; use a workspace-relative path.")

        target = (self._root / candidate).resolve()
        if not target.is_relative_to(self._root):
            raise ToolError(f"Path escapes the workspace sandbox: {path!r}")
        return target


class FileReadTool(_SandboxedFileTool):
    """Read a text file from the sandboxed workspace directory."""

    @property
    def name(self) -> str:
        return "file_read"

    @property
    def description(self) -> str:
        return "Read a text file located inside the sandboxed workspace directory."

    @property
    def risk(self) -> str:
        return "protected"

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Workspace-relative file path to read.",
                }
            },
            "required": ["path"],
        }

    def run(self, path: str | None = None, **kwargs: Any) -> str:
        target = self._resolve(path)
        if not target.is_file():
            raise ToolError(f"File not found: {path}")

        # Text-mode read(n) takes a character count, so ask for one extra
        # character to detect truncation without loading a multi-gigabyte file.
        with target.open("r", encoding="utf-8", errors="replace") as handle:
            content = handle.read(_MAX_READ_CHARS + 1)
        if len(content) > _MAX_READ_CHARS:
            content = content[:_MAX_READ_CHARS] + "\n...[truncated]"
        return f"--- {path} ---\n{content}"


class FileWriteTool(_SandboxedFileTool):
    """Write a text file inside the sandboxed workspace directory."""

    @property
    def name(self) -> str:
        return "file_write"

    @property
    def description(self) -> str:
        return "Write text to a file inside the sandboxed workspace directory."

    @property
    def risk(self) -> str:
        return "protected"

    @property
    def requires_confirmation(self) -> bool:
        return True

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Workspace-relative file path to write.",
                },
                "content": {
                    "type": "string",
                    "description": "Text content to write to the file.",
                },
            },
            "required": ["path", "content"],
        }

    def run(self, path: str | None = None, content: str = "", **kwargs: Any) -> str:
        target = self._resolve(path)
        body = str(content)
        if len(body) > _MAX_WRITE_CHARS:
            raise ToolError(
                f"Content exceeds the {_MAX_WRITE_CHARS}-character tool limit; "
                "write the file in smaller parts."
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
        return f"Wrote {len(body)} characters to {path}."
