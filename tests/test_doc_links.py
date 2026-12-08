"""A relative link in the prose must point at a file that exists."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web" / "tools"))

import check_docs_index  # noqa: E402


def test_a_link_to_an_existing_file_passes(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "GUIDE.md").write_text("see [setup](./SETUP.md)\n", encoding="utf-8")
    (tmp_path / "docs" / "SETUP.md").write_text("# setup\n", encoding="utf-8")

    result = check_docs_index.check_doc_links(tmp_path)

    assert result["ok"] is True
    assert result["pages"] == 2


def test_a_rotten_link_is_reported_with_its_page(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "GUIDE.md").write_text("see [gone](./GONE.md)\n", encoding="utf-8")

    result = check_docs_index.check_doc_links(tmp_path)

    assert result["ok"] is False
    assert "docs/GUIDE.md -> ./GONE.md" in result["problems"]


def test_an_anchor_and_an_absolute_url_are_skipped(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "GUIDE.md").write_text(
        "[here](#install) [web](https://example.com/x) [mail](mailto:a@b.test)\n",
        encoding="utf-8",
    )

    assert check_docs_index.check_doc_links(tmp_path)["ok"] is True


def test_the_published_tree_has_no_rotten_links() -> None:
    root = Path(__file__).resolve().parent.parent

    result = check_docs_index.check_doc_links(root)

    assert result["ok"] is True, result["problems"][:5]
    assert result["pages"] >= 20
