"""A text token below the AA floor must fail the contrast check."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web" / "tools"))

import check_contrast  # noqa: E402

GOOD = """
:root {
  --bg: #08090d;
  --bg-2: #0b0d13;
  --surface: #111420;
  --surface-2: #171b27;
  --text: #f2f5fb;
  --text-2: #c9cfdd;
  --text-3: #7b8396;
  --danger: #ff6b78;
  --accent: #7aa2ff;
  --teal: #5eead4;
  --violet: #b79cff;
  --rose: #f0a6c8;
  --gold: #f3c77b;
}
html[data-theme="light"] {
  --bg: #f7f6f2;
  --bg-2: #fffefb;
  --surface: #ffffff;
  --surface-2: #ffffff;
  --text: #14161c;
  --text-2: #4c5362;
  --text-3: #6b717f;
  --danger: #c8404c;
  --accent: #4567e4;
  --teal: #0c7f6f;
  --violet: #7758e5;
  --rose: #b84a79;
  --gold: #936923;
}
"""


def make_tree(root: Path, body: str) -> Path:
    css = root / "web" / "web" / "assets" / "css"
    css.mkdir(parents=True)
    (css / "app.css").write_text(body, encoding="utf-8")
    return root


def test_contrast_maths_matches_wcag_reference():
    # Black on white is the canonical 21:1 pair.
    assert round(check_contrast.contrast("#000000", "#ffffff"), 2) == 21.0
    assert round(check_contrast.contrast("#ffffff", "#ffffff"), 2) == 1.0
    assert check_contrast.contrast("rgba(0,0,0,0.5)", "#ffffff") is None


def test_a_compliant_stylesheet_passes(tmp_path: Path) -> None:
    assert check_contrast.check(make_tree(tmp_path, GOOD))["ok"] is True


def test_secondary_text_below_the_floor_is_reported(tmp_path: Path) -> None:
    root = make_tree(tmp_path, GOOD.replace("--text-3: #6b717f;", "--text-3: #b9bdc7;"))

    result = check_contrast.check(root)

    assert result["ok"] is False
    assert any("text-3" in problem for problem in result["problems"])


def test_a_graphics_token_below_three_to_one_is_reported(tmp_path: Path) -> None:
    # Gold at 2.81:1 on the light background was the original defect.
    root = make_tree(tmp_path, GOOD.replace("--gold: #936923;", "--gold: #c08a2e;"))

    result = check_contrast.check(root)

    assert any("gold" in problem for problem in result["problems"])


def test_the_published_stylesheet_passes() -> None:
    root = Path(__file__).resolve().parent.parent

    result = check_contrast.check(root)

    assert result["ok"] is True, result["problems"]
    # app.css alone contributes 48 pairs; the other stylesheets add their own.
    assert result["pairs"] >= 70
    assert result["files"] >= 6
