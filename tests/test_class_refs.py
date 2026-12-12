"""A class selector used by a script must be declared by markup or by a script."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web" / "tools"))

import check_classes  # noqa: E402


def make_tree(root: Path) -> Path:
    site = root / "web" / "web"
    (site / "assets" / "js").mkdir(parents=True)
    (site / "index.html").write_text('<div class="known"></div>\n', encoding="utf-8")
    return site


def test_a_declared_class_passes(tmp_path: Path) -> None:
    site = make_tree(tmp_path)
    (site / "assets" / "js" / "app.js").write_text(
        'document.querySelector(".known");\n', encoding="utf-8"
    )

    assert check_classes.check(site)["ok"] is True


def test_an_undeclared_class_is_reported(tmp_path: Path) -> None:
    site = make_tree(tmp_path)
    (site / "assets" / "js" / "app.js").write_text(
        'document.querySelector(".ghost");\n', encoding="utf-8"
    )

    result = check_classes.check(site)

    assert result["ok"] is False
    assert any("app.js" in p and "ghost" in p for p in result["problems"])


def test_a_runtime_class_counts_as_declared(tmp_path: Path) -> None:
    site = make_tree(tmp_path)
    (site / "assets" / "js" / "app.js").write_text(
        'el("div", { class: "created" });\ndocument.querySelector(".created");\n',
        encoding="utf-8",
    )

    assert check_classes.check(site)["ok"] is True


def test_a_template_class_counts_as_declared(tmp_path: Path) -> None:
    site = make_tree(tmp_path)
    (site / "assets" / "js" / "app.js").write_text(
        'el("div", { class: `session${active ? " is-active" : ""}` });\n'
        'document.querySelector(".session");\n',
        encoding="utf-8",
    )

    assert check_classes.check(site)["ok"] is True


def test_the_published_scripts_have_no_rotten_class_selectors() -> None:
    root = Path(__file__).resolve().parent.parent

    result = check_classes.check(root / "web" / "web")

    assert result["ok"] is True, result["problems"]
    assert result["files"] >= 5
