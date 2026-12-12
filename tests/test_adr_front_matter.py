"""An ADR without a date cannot be ordered against the others."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web" / "tools"))

import check_docs_index  # noqa: E402

GOOD = "# 0001\n\n- **Status:** Accepted\n- **Date:** 2026-01-02\n"


def _adr_dir(root: Path) -> Path:
    adr = root / "docs" / "adr"
    adr.mkdir(parents=True)
    return adr


def test_a_complete_record_passes(tmp_path: Path) -> None:
    adr = _adr_dir(tmp_path)
    (adr / "0001-good.md").write_text(GOOD, encoding="utf-8")

    result = check_docs_index.check_adr_front_matter(tmp_path)

    assert result["ok"] is True
    assert result["files"] == 1


def test_a_missing_date_is_reported(tmp_path: Path) -> None:
    adr = _adr_dir(tmp_path)
    (adr / "0002-no-date.md").write_text("# 0002\n\n- **Status:** Accepted\n", encoding="utf-8")

    problems = check_docs_index.check_adr_front_matter(tmp_path)["problems"]

    assert any("Date" in problem for problem in problems)


def test_an_unknown_status_is_reported_with_the_allowed_set(tmp_path: Path) -> None:
    adr = _adr_dir(tmp_path)
    (adr / "0003-bad.md").write_text(
        "# 0003\n\n- **Status:** Maybe\n- **Date:** 2026-01-02\n", encoding="utf-8"
    )

    problems = check_docs_index.check_adr_front_matter(tmp_path)["problems"]

    assert len(problems) == 1
    assert "Accepted" in problems[0] and "frozenset" not in problems[0]


def test_the_published_adrs_all_pass() -> None:
    # The real tree is the point of the check, not the synthetic one.
    root = Path(__file__).resolve().parent.parent

    result = check_docs_index.check_adr_front_matter(root)

    assert result["ok"] is True, result["problems"]
    assert result["files"] >= 30


def test_every_delivery_guard_is_invoked_by_ci() -> None:
    from check_docs_index import check_ci_tool_coverage

    root = Path(__file__).resolve().parent.parent

    result = check_ci_tool_coverage(root)

    assert result["ok"] is True, result["problems"]
    assert len(result["tools"]) >= 9


def test_the_ci_matrix_tests_the_declared_floor() -> None:
    from check_docs_index import check_ci_matrix

    root = Path(__file__).resolve().parent.parent

    result = check_ci_matrix(root)

    assert result["ok"] is True, result["problems"]
    assert result["floor"] in result["versions"]
