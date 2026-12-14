"""The README command table and the CLI's own /help must list the same commands."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web" / "tools"))

import check_docs_index  # noqa: E402


def test_a_missing_command_is_reported(tmp_path: Path) -> None:
    cli = tmp_path / "dream_ai"
    cli.mkdir()
    (cli / "cli.py").write_text(
        'HELP_TEXT = """\\\n  /help  Show help\n  /stats Show costs\n"""\n',
        encoding="utf-8",
    )
    (tmp_path / "README.md").write_text("| `/help` | Help |\n", encoding="utf-8")

    result = check_docs_index.check_command_docs(tmp_path)

    assert result["ok"] is False
    assert any("stats" in item for item in result["problems"])


def test_a_matching_table_passes(tmp_path: Path) -> None:
    cli = tmp_path / "dream_ai"
    cli.mkdir()
    (cli / "cli.py").write_text(
        'HELP_TEXT = """\\\n  /help Show help\n  /stats Show costs\n"""\n',
        encoding="utf-8",
    )
    (tmp_path / "README.md").write_text(
        "| `/help` | Help |\n| `/stats` | Costs |\n", encoding="utf-8"
    )

    assert check_docs_index.check_command_docs(tmp_path)["ok"] is True


def test_the_published_command_table_is_complete() -> None:
    root = Path(__file__).resolve().parent.parent

    result = check_docs_index.check_command_docs(root)

    assert result["ok"] is True, result["problems"]
    assert "/help" in result["commands"] or "help" in result["commands"]
    assert len(result["commands"]) >= 12
