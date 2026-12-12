"""The built-in file tools must stay inside their workspace, in every spelling."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dream_ai.exceptions import ToolError  # noqa: E402
from dream_ai.tools.builtin.files import FileReadTool, FileWriteTool  # noqa: E402


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    (tmp_path / "notes.txt").write_text("hello", encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("path", ["", "   ", None, "\x00bad", "CON", "aux.txt"])
def test_an_invalid_name_is_refused_with_our_error(workspace: Path, path) -> None:
    with pytest.raises(ToolError):
        FileReadTool(workspace).run(path=path)


@pytest.mark.parametrize(
    "path",
    ["../outside.txt", "a/../../outside.txt", "/etc/passwd", "C:\\Windows\\win.ini"],
)
def test_an_escaping_path_is_refused(workspace: Path, path: str) -> None:
    with pytest.raises(ToolError):
        FileReadTool(workspace).run(path=path)


def test_a_symlink_cannot_escape_the_workspace(workspace: Path) -> None:
    outside = workspace.parent / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    try:
        (workspace / "link.txt").symlink_to(outside)
    except OSError as exc:
        pytest.skip(f"symlinks need elevated privileges on Windows: {exc}")

    with pytest.raises(ToolError):
        FileReadTool(workspace).run(path="link.txt")


def test_an_inside_file_round_trips(workspace: Path) -> None:
    FileWriteTool(workspace).run(path="new.txt", content="内容")

    result = FileReadTool(workspace).run(path="new.txt")

    assert "内容" in str(result)


def test_a_very_long_segment_is_refused(workspace: Path) -> None:
    with pytest.raises(ToolError):
        FileReadTool(workspace).run(path="a" * 300)
