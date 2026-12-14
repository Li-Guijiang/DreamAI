"""A guard must be invoked exactly once by CI: neither zero nor twice."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web" / "tools"))

import check_docs_index  # noqa: E402

STEPS = """name: CI
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Check CSS
        run: python web/tools/check_css.py
      - name: Check classes
        run: python web/tools/check_classes.py
"""


def make_tree(root: Path, extra: str = "") -> Path:
    workflow = root / ".github" / "workflows"
    workflow.mkdir(parents=True)
    (workflow / "ci.yml").write_text(STEPS + extra, encoding="utf-8")
    tools = root / "web" / "tools"
    tools.mkdir(parents=True)
    for name in ("check_css.py", "check_classes.py"):
        (tools / name).write_text("", encoding="utf-8")
    return root


def test_each_guard_once_passes(tmp_path: Path) -> None:
    assert check_docs_index.check_ci_tool_coverage(make_tree(tmp_path))["ok"] is True


def test_a_guard_invoked_twice_is_reported(tmp_path: Path) -> None:
    duplicate = """      - name: Check CSS again
        run: python web/tools/check_css.py
"""
    result = check_docs_index.check_ci_tool_coverage(make_tree(tmp_path, duplicate))

    assert result["ok"] is False
    assert any("check_css.py" in item and "2 times" in item for item in result["problems"])


def test_a_guard_never_invoked_is_reported(tmp_path: Path) -> None:
    root = make_tree(tmp_path)
    (root / "web" / "tools" / "check_contrast.py").write_text("", encoding="utf-8")

    result = check_docs_index.check_ci_tool_coverage(root)

    assert any("check_contrast.py" in item for item in result["problems"])


def test_the_published_workflow_has_no_duplicate_invocation() -> None:
    root = Path(__file__).resolve().parent.parent

    result = check_docs_index.check_ci_tool_coverage(root)

    assert result["ok"] is True, result["problems"]
    assert len(result["tools"]) >= 12
