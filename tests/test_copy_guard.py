"""The copy guard must catch both banned wording and pictographs."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web" / "tools"))
import check_copy  # noqa: E402


def test_the_published_tree_is_clean(tmp_path: Path):
    assert check_copy.check()["ok"] is True


def test_a_banned_word_is_reported(tmp_path: Path):
    (tmp_path / "README.md").write_text("这是一份保姆级教程\n", encoding="utf-8")

    result = check_copy.check(tmp_path)

    assert result["ok"] is False
    assert any(item["value"] == "保姆级" for item in result["findings"])


def test_a_pictograph_is_reported(tmp_path: Path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "guide.md").write_text("注意 ⚠ 请确认\n", encoding="utf-8")

    result = check_copy.check(tmp_path)

    assert result["ok"] is False
    assert any(item["kind"] == "pictograph" for item in result["findings"])


def test_banned_wording_in_frontend_copy_is_reported(tmp_path: Path):
    (tmp_path / "web" / "web").mkdir(parents=True)
    (tmp_path / "web" / "web" / "app.js").write_text('toast("保姆级教程");\n', encoding="utf-8")

    result = check_copy.check(tmp_path)

    assert result["ok"] is False
    assert any(item["file"].endswith("app.js") for item in result["findings"])


def test_a_frontend_status_glyph_is_not_a_finding(tmp_path: Path):
    (tmp_path / "web" / "web").mkdir(parents=True)
    (tmp_path / "web" / "web" / "app.js").write_text(
        'const mark = ok ? "✓" : "!";\n', encoding="utf-8"
    )

    assert check_copy.check(tmp_path)["ok"] is True


def test_the_cli_emits_parseable_json():
    tool = ROOT / "web" / "tools" / "check_copy.py"

    done = subprocess.run(
        [sys.executable, str(tool), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )

    payload = json.loads(done.stdout)
    assert done.returncode == 0
    assert payload["ok"] is True
    assert payload["files"] > 0


def test_functional_terminal_glyphs_are_allowed(tmp_path: Path):
    (tmp_path / "README.md").write_text("状态 → 完成；spinner ◐◑\n", encoding="utf-8")

    assert check_copy.check(tmp_path)["ok"] is True
