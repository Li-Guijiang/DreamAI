"""Workflow choices adopted from mature projects must remain enabled."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web" / "tools"))

import check_workflow  # noqa: E402

PYPROJECT = '''[tool.pytest.ini_options]
strict = true

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "C4", "PTH", "T10", "PIE", "RET", "YTT", "RUF", "SIM", "PLW1510"]
'''


def make_tree(root: Path, pyproject: str = PYPROJECT, precommit: str = "ruff-pre-commit") -> Path:
    (root / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    (root / ".github" / "workflows").mkdir(parents=True)
    (root / ".github" / "workflows" / "ci.yml").write_text(
        "python web/tools/bench.py\n", encoding="utf-8"
    )
    (root / ".github" / "dependabot.yml").write_text("version: 2\n", encoding="utf-8")
    (root / ".pre-commit-config.yaml").write_text(precommit, encoding="utf-8")
    (root / "SECURITY.md").write_text("# Security\n", encoding="utf-8")
    return root


def test_a_complete_workflow_passes(tmp_path: Path) -> None:
    result = check_workflow.check(make_tree(tmp_path))

    assert result["ok"] is True, result["problems"]


def test_disabling_strict_markers_fails(tmp_path: Path) -> None:
    root = make_tree(tmp_path, pyproject=PYPROJECT.replace("strict = true", "strict = false"))

    result = check_workflow.check(root)

    assert any("strict" in problem for problem in result["problems"])


def test_dropping_a_ruff_rule_fails(tmp_path: Path) -> None:
    root = make_tree(tmp_path, pyproject=PYPROJECT.replace('"SIM", ', ""))

    result = check_workflow.check(root)

    assert any("SIM" in problem for problem in result["problems"])


def test_a_missing_security_policy_fails(tmp_path: Path) -> None:
    root = make_tree(tmp_path)
    (root / "SECURITY.md").unlink()

    result = check_workflow.check(root)

    assert any("SECURITY.md" in problem for problem in result["problems"])


def test_a_precommit_file_without_ruff_fails(tmp_path: Path) -> None:
    root = make_tree(tmp_path, precommit="repos: []\n")

    result = check_workflow.check(root)

    assert any("pre-commit" in problem for problem in result["problems"])


def test_the_published_workflow_is_intact() -> None:
    root = Path(__file__).resolve().parent.parent

    result = check_workflow.check(root)

    assert result["ok"] is True, result["problems"]
    assert result["strict"] is True
    assert result["rules"] >= 12
