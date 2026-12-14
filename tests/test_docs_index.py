"""An unindexed ADR is effectively lost."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "web" / "tools" / "check_docs_index.py"

sys.path.insert(0, str(TOOL.parent))
import check_docs_index  # noqa: E402


def make_tree(tmp_path: Path) -> Path:
    # A synthetic CI workflow that names every real delivery tool: the CI
    # coverage check is part of this CLI too.
    workflow = tmp_path / ".github" / "workflows" / "ci.yml"
    workflow.parent.mkdir(parents=True)
    names = sorted(path.name for path in TOOL.parent.glob("check_*.py"))
    workflow.write_text(
        'python-version: ["3.11", "3.12", "3.13"]\n' + "\n".join(names) + "\n",
        encoding="utf-8",
    )
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nrequires-python = ">=3.11"\n', encoding="utf-8"
    )
    # The CLI also checks that the README documents every /help command.
    cli = tmp_path / "dream_ai"
    cli.mkdir(exist_ok=True)
    (cli / "cli.py").write_text(
        'HELP_TEXT = """\\\n  /help Show help\n"""\n', encoding="utf-8"
    )

    # The CLI also checks that the README documents every /help command.
    cli = tmp_path / "dream_ai"
    cli.mkdir(exist_ok=True)
    (cli / "cli.py").write_text(
        'HELP_TEXT = """\\\n  /help Show help\n"""\n', encoding="utf-8"
    )

    (tmp_path / "README.md").write_text("| `/help` | Help |\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("| `/help` | Help |\n", encoding="utf-8")

    docs = tmp_path / "docs"
    adr = docs / "adr"
    adr.mkdir(parents=True)
    (adr / "0001-first.md").write_text(
        "# first\n\n- **Status:** Accepted\n- **Date:** 2026-01-02\n", encoding="utf-8"
    )
    (adr / "README.md").write_text(
        "| ADR | Title |\n|---|---|\n| [0001](./0001-first.md) | First |\n",
        encoding="utf-8",
    )
    (docs / "GUIDE.md").write_text("# guide", encoding="utf-8")
    (docs / "README.md").write_text(
        "| Document | Contents |\n|---|---|\n| [GUIDE.md](./GUIDE.md) | Guide |\n",
        encoding="utf-8",
    )
    return tmp_path


def test_the_published_indexes_are_complete():
    result = check_docs_index.check()

    assert result["ok"] is True
    assert result["adr"]["files"] >= 20
    assert result["docs"]["files"] >= 10


def test_an_unindexed_adr_is_reported(tmp_path):
    root = make_tree(tmp_path)
    (root / "docs" / "adr" / "0002-second.md").write_text(
        "# second\n\n- **Status:** Accepted\n- **Date:** 2026-01-02\n", encoding="utf-8"
    )

    result = check_docs_index.check_adr_index(root)

    assert result["ok"] is False
    assert "0002-second.md" in result["missing"]


def test_a_broken_adr_link_is_reported(tmp_path):
    root = make_tree(tmp_path)
    index = root / "docs" / "adr" / "README.md"
    index.write_text(
        index.read_text(encoding="utf-8") + "| [x](./9999-gone.md) | |\n", encoding="utf-8"
    )

    assert "9999-gone.md" in check_docs_index.check_adr_index(root)["broken"]


def test_a_gap_in_adr_numbering_is_reported(tmp_path):
    root = make_tree(tmp_path)
    (root / "docs" / "adr" / "0003-third.md").write_text(
        "# third\n\n- **Status:** Accepted\n- **Date:** 2026-01-02\n", encoding="utf-8"
    )

    result = check_docs_index.check_adr_index(root)

    assert 2 in result["gaps"]
    assert result["ok"] is False


def test_duplicate_adr_numbers_are_reported(tmp_path):
    root = make_tree(tmp_path)
    (root / "docs" / "adr" / "0001-also-first.md").write_text("# other", encoding="utf-8")

    result = check_docs_index.check_adr_index(root)

    assert 1 in result["duplicates"]
    assert result["ok"] is False


def test_the_published_adr_sequence_has_no_gaps():
    assert check_docs_index.check_adr_index()["gaps"] == []
    assert check_docs_index.check_adr_index()["duplicates"] == []


def test_an_unindexed_document_is_reported(tmp_path):
    root = make_tree(tmp_path)
    (root / "docs" / "SETUP.md").write_text("# setup", encoding="utf-8")

    result = check_docs_index.check_docs_index(root)

    assert result["ok"] is False
    assert "SETUP.md" in result["missing"]


def test_the_adr_directory_itself_is_not_treated_as_a_document(tmp_path):
    root = make_tree(tmp_path)

    assert check_docs_index.check_docs_index(root)["ok"] is True


def test_a_missing_index_fails_closed(tmp_path):
    root = make_tree(tmp_path)
    (root / "docs" / "README.md").unlink()

    assert check_docs_index.check_docs_index(root)["ok"] is False


def test_the_cli_succeeds_for_the_published_indexes():
    done = subprocess.run([sys.executable, str(TOOL)], capture_output=True, text=True, check=False)

    assert done.returncode == 0
    assert "docs index: OK" in done.stdout


def test_the_cli_emits_parseable_json(tmp_path):
    root = make_tree(tmp_path)

    done = subprocess.run(
        [sys.executable, str(TOOL), "--root", str(root), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )

    payload = json.loads(done.stdout)
    assert done.returncode == 0
    # New checks are added to this CLI over time; asserting the exact key set
    # made every addition look like a regression. Require the stable core only.
    assert {"adr", "docs", "examples", "frontMatter", "links", "ok"} <= set(payload)
    assert {"gaps", "duplicates"} <= set(payload["adr"])
    assert "unmentioned" in payload["examples"]
    assert "problems" in payload["frontMatter"]
    assert "problems" in payload["links"]
    assert "problems" in payload["ciTools"]


def test_the_cli_rejects_an_incomplete_index(tmp_path):
    root = make_tree(tmp_path)
    (root / "docs" / "adr" / "0003-third.md").write_text(
        "# third\n\n- **Status:** Accepted\n- **Date:** 2026-01-02\n", encoding="utf-8"
    )

    done = subprocess.run(
        [sys.executable, str(TOOL), "--root", str(root)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert done.returncode == 1
    assert "ADR GAP" in done.stdout


def test_an_example_missing_from_the_setup_guide_is_reported(tmp_path):
    root = make_tree(tmp_path)
    (root / "examples").mkdir()
    (root / "examples" / "demo.py").write_text("print('x')\n", encoding="utf-8")
    (root / "docs" / "SETUP.md").write_text("# Setup\n", encoding="utf-8")

    result = check_docs_index.check(root)

    assert result["examples"]["unmentioned"] == ["demo.py"]
    assert result["ok"] is False


def test_a_documented_example_passes(tmp_path):
    root = make_tree(tmp_path)
    (root / "examples").mkdir()
    (root / "examples" / "demo.py").write_text("print('x')\n", encoding="utf-8")
    (root / "docs" / "SETUP.md").write_text(
        "# Setup\n\npython examples/demo.py\n", encoding="utf-8"
    )

    assert check_docs_index.check(root)["examples"]["ok"] is True
