"""An undefined CSS variable must be reported, but runtime ones are allowed."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web" / "tools"))

import check_css  # noqa: E402


def make_tree(root: Path) -> Path:
    css = root / "web" / "web" / "assets" / "css"
    js = root / "web" / "web" / "assets" / "js"
    css.mkdir(parents=True)
    js.mkdir(parents=True)
    return css, js


def test_a_defined_variable_passes(tmp_path: Path) -> None:
    css, _js = make_tree(tmp_path)
    (css / "app.css").write_text(
        ":root { --panel: #fff; }\n.x { background: var(--panel); }\n", encoding="utf-8"
    )

    result = check_css.check(tmp_path)

    assert result["ok"] is True


def test_an_undefined_variable_is_reported_with_its_file(tmp_path: Path) -> None:
    css, _js = make_tree(tmp_path)
    (css / "app.css").write_text(".x { background: var(--ghost); }\n", encoding="utf-8")

    result = check_css.check(tmp_path)

    assert result["ok"] is False
    assert any("app.css" in p and "--ghost" in p for p in result["problems"])


def test_a_runtime_variable_is_allowed(tmp_path: Path) -> None:
    css, js = make_tree(tmp_path)
    (css / "app.css").write_text(".x { transform: translate(var(--dx, 0)); }\n", encoding="utf-8")
    (js / "motion.js").write_text('el.style.setProperty("--dx", "1px");\n', encoding="utf-8")

    assert check_css.check(tmp_path)["ok"] is True


def test_the_published_stylesheets_have_no_undefined_variables() -> None:
    root = Path(__file__).resolve().parent.parent

    result = check_css.check(root)

    assert result["ok"] is True, result["problems"]
    assert result["files"] >= 5
