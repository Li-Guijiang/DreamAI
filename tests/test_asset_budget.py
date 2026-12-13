"""The shipped assets stay inside their declared byte budget."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web" / "tools"))

import check_budget  # noqa: E402


def make_tree(root: Path) -> Path:
    site = root / "web" / "web"
    (site / "assets" / "css").mkdir(parents=True)
    (site / "assets" / "js").mkdir(parents=True)
    (site / "index.html").write_text("<html></html>", encoding="utf-8")
    return site


def test_a_small_payload_passes(tmp_path: Path) -> None:
    site = make_tree(tmp_path)
    (site / "assets" / "css" / "app.css").write_text(":root{--x:1}" * 20, encoding="utf-8")
    (site / "assets" / "js" / "app.js").write_text("const a=1;\n" * 20, encoding="utf-8")

    assert check_budget.check(tmp_path)["ok"] is True


def test_an_oversized_file_is_reported(tmp_path: Path) -> None:
    site = make_tree(tmp_path)
    (site / "assets" / "js" / "app.js").write_text(
        "x" * (check_budget.BUDGETS["file"] + 1), encoding="utf-8"
    )

    result = check_budget.check(tmp_path)

    assert result["ok"] is False
    assert any("app.js" in problem for problem in result["problems"])


def test_an_oversized_total_is_reported(tmp_path: Path) -> None:
    site = make_tree(tmp_path)
    chunk = "y" * (check_budget.BUDGETS["file"] - 1024)
    for index in range(2):
        (site / "assets" / "css" / f"big{index}.css").write_text(chunk, encoding="utf-8")

    result = check_budget.check(tmp_path)

    assert any("css: total" in problem for problem in result["problems"])


def test_an_oversized_page_is_reported(tmp_path: Path) -> None:
    site = make_tree(tmp_path)
    (site / "index.html").write_text(
        "z" * (check_budget.BUDGETS["html_page"] + 1), encoding="utf-8"
    )

    result = check_budget.check(tmp_path)

    assert any("index.html" in problem for problem in result["problems"])


def test_a_file_that_cannot_compress_is_reported(tmp_path: Path) -> None:
    site = make_tree(tmp_path)
    # Incompressible bytes: a data URI or a checked-in binary dressed as JS.
    import os

    (site / "assets" / "js" / "blob.js").write_bytes(os.urandom(20 * 1024))

    result = check_budget.check(tmp_path)

    assert any("barely compresses" in problem for problem in result["problems"])


def test_the_published_assets_pass() -> None:
    root = Path(__file__).resolve().parent.parent

    result = check_budget.check(root)

    assert result["ok"] is True, result["problems"]
    assert result["files"] >= 20


def test_an_oversized_vendor_library_is_reported(tmp_path: Path) -> None:
    site = make_tree(tmp_path)
    vendor = site / "assets" / "vendor"
    vendor.mkdir(parents=True)
    (vendor / "lib.min.js").write_text(
        "v" * (check_budget.BUDGETS["vendor_total"] + 1), encoding="utf-8"
    )

    result = check_budget.check(tmp_path)

    assert any("vendor" in problem for problem in result["problems"])


def test_vendor_files_are_included_in_the_snapshot() -> None:
    root = Path(__file__).resolve().parent.parent

    result = check_budget.check(root)

    assert result["vendor"] > 0
    assert result["files"] >= 24
