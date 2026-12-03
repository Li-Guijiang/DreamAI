"""The artifact preview renders model output and must stay origin-isolated."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web" / "tools"))
import check_site  # noqa: E402


def test_the_published_preview_is_isolated():
    assert check_site.sandbox_issues(ROOT / "web" / "web") == []


def test_allow_same_origin_is_rejected(tmp_path: Path):
    (tmp_path / "index.html").write_text(
        '<iframe id="canvasFrame" sandbox="allow-scripts allow-same-origin"></iframe>',
        encoding="utf-8",
    )

    issues = check_site.sandbox_issues(tmp_path)

    assert any("allow-same-origin" in item for item in issues)


def test_missing_sandbox_is_rejected(tmp_path: Path):
    (tmp_path / "index.html").write_text(
        '<iframe id="canvasFrame"></iframe>', encoding="utf-8"
    )

    assert any("no sandbox" in item for item in check_site.sandbox_issues(tmp_path))


def test_the_guard_ignores_unrelated_iframes(tmp_path: Path):
    (tmp_path / "index.html").write_text(
        '<iframe id="other" sandbox="allow-forms"></iframe>', encoding="utf-8"
    )

    assert check_site.sandbox_issues(tmp_path) == []
