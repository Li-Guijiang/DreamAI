"""Keep the documentation indexes aligned with the files on disk.

Every ADR gets a row in ``docs/adr/README.md`` and every top-level document a
row in ``docs/README.md``. Forgetting the row does not break a build, so it
happens quietly and stays broken until somebody notices. This tool turns the
convention into a CI check.

Read-only. Exits non-zero when an index is missing an entry or points at a
file that does not exist.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DOCS = ROOT / "docs"
ADR = DOCS / "adr"
INDEX = DOCS / "README.md"
ADR_INDEX = ADR / "README.md"
LOCAL_LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
ADR_FILE = re.compile(r"^\d{4}-.+\.md$")
ADR_STATUS = re.compile(r"\*\*Status:\*\*\s*(\w+)")
ADR_DATE = re.compile(r"\*\*Date:\*\*\s*\d{4}-\d{2}-\d{2}")
ADR_STATUSES = ("Accepted", "Deprecated", "Proposed", "Superseded")


def links_in(text: str) -> list[str]:
    """Local markdown targets referenced from one index page."""
    return [
        target
        for target in LOCAL_LINK.findall(text)
        if not target.startswith(("http://", "https://", "#", "mailto:"))
    ]


def check_ci_tool_coverage(root: Path = ROOT) -> dict:
    """Every delivery tool in ``web/tools`` is invoked by CI.

    A guard nobody runs cannot rot, but it also cannot protect anything. When a
    new check is added locally and forgotten in the workflow, the local suite is
    greener than CI with no explanation.
    """
    workflow = root / ".github" / "workflows" / "ci.yml"
    tools = sorted(
        path.name for path in (root / "web" / "tools").glob("check_*.py")
    )
    if not workflow.is_file():
        return {"tools": tools, "problems": ["ci.yml is missing"], "ok": False}
    text = workflow.read_text(encoding="utf-8")
    problems = [name for name in tools if name not in text]
    return {"tools": tools, "problems": problems, "ok": not problems}


def check_doc_links(root: Path = ROOT) -> dict:
    """Every relative link in the prose points at a file that exists.

    A link that rots is worse than no link: the reader assumes the page was
    written against a tree that still exists. This covers the README, every
    page under ``docs/`` and the two sub-readmes that carry paths.
    """
    candidates = [root / "README.md", *sorted((root / "docs").rglob("*.md"))]
    for extra in ("desktop/README.md", "web/tools/README.md", "assets/README.md"):
        candidates.append(root / extra)
    # Count only the pages that are actually read, so the summary line is honest.
    pages = [page for page in candidates if page.is_file()]
    problems: list[str] = []
    for page in pages:
        for target in LOCAL_LINK.findall(page.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            clean = target.split("#", 1)[0]
            if not clean:
                continue
            if not (page.parent / clean).exists():
                problems.append(f"{page.relative_to(root).as_posix()} -> {clean}")
    return {"pages": len(pages), "problems": problems, "ok": not problems}


def check_adr_front_matter(root: Path = ROOT) -> dict:
    """Every ADR states its status and the day it was accepted.

    A decision record without a date cannot be ordered against the others, and
    "when did we change this?" is the first question anyone asks of it.
    """
    adr = root / "docs" / "adr"
    problems: list[str] = []
    files = sorted(p for p in adr.glob("*.md") if ADR_FILE.match(p.name))
    for path in files:
        text = path.read_text(encoding="utf-8")
        status = ADR_STATUS.search(text)
        if not status:
            problems.append(f"{path.name}: no **Status:** line")
        elif status.group(1) not in ADR_STATUSES:
            problems.append(
                f"{path.name}: status {status.group(1)!r} is not one of {', '.join(ADR_STATUSES)}"
            )
        if not ADR_DATE.search(text):
            problems.append(f"{path.name}: no **Date:** line in YYYY-MM-DD form")
    return {"files": len(files), "problems": problems, "ok": not problems}


def check_adr_index(root: Path = ROOT) -> dict:
    adr = root / "docs" / "adr"
    index = adr / "README.md"
    if not index.is_file():
        return {"missing": [], "broken": [], "gaps": [], "duplicates": [], "files": 0, "ok": False}
    listed = {
        Path(target).name
        for target in links_in(index.read_text(encoding="utf-8"))
        if target.endswith(".md")
    }
    files = {p.name for p in adr.glob("*.md") if ADR_FILE.match(p.name)}
    numbers = sorted(int(name[:4]) for name in files)
    gaps = sorted(set(range(1, max(numbers) + 1)) - set(numbers)) if numbers else []
    duplicates = sorted(number for number in set(numbers) if numbers.count(number) > 1)
    return {
        "files": len(files),
        "missing": sorted(files - listed),
        "broken": sorted(target for target in listed if not (adr / target).is_file()),
        "gaps": gaps,
        "duplicates": duplicates,
        "ok": not (files - listed)
        and not any(not (adr / target).is_file() for target in listed)
        and not gaps
        and not duplicates,
    }


def check_docs_index(root: Path = ROOT) -> dict:
    docs = root / "docs"
    index = docs / "README.md"
    if not index.is_file():
        return {"missing": [], "broken": [], "files": 0, "ok": False}
    listed = {
        Path(target).name
        for target in links_in(index.read_text(encoding="utf-8"))
        if target.endswith(".md") and target.startswith("./")
    }
    files = {p.name for p in docs.glob("*.md") if p.name != "README.md"}
    # ADRs are linked through their own index rather than the document map.
    files.discard("adr")
    return {
        "files": len(files),
        "missing": sorted(files - listed),
        "broken": sorted(target for target in listed if not (docs / target).is_file()),
        "ok": not (files - listed) and not any(not (docs / target).is_file() for target in listed),
    }


def check_examples(root: Path = ROOT) -> dict:
    """Every script in ``examples/`` must be mentioned in the setup guide.

    An undocumented example is dead weight: nobody runs it, so it rots until
    the next reader copies it and finds it broken.
    """
    examples = root / "examples"
    guide = root / "docs" / "SETUP.md"
    if not examples.is_dir() or not guide.is_file():
        return {"files": 0, "unmentioned": [], "ok": True}
    text = guide.read_text(encoding="utf-8")
    names = sorted(path.name for path in examples.glob("*.py"))
    unmentioned = [name for name in names if name not in text]
    return {"files": len(names), "unmentioned": unmentioned, "ok": not unmentioned}


def check(root: Path = ROOT) -> dict:
    adr = check_adr_index(root)
    docs = check_docs_index(root)
    examples = check_examples(root)
    front = check_adr_front_matter(root)
    links = check_doc_links(root)
    ci = check_ci_tool_coverage(root)
    return {
        "adr": adr,
        "docs": docs,
        "examples": examples,
        "frontMatter": front,
        "links": links,
        "ciTools": ci,
        "ok": (
            adr["ok"] and docs["ok"] and examples["ok"] and front["ok"]
            and links["ok"] and ci["ok"]
        ),
    }


def _format(result: dict) -> str:
    lines = [f"docs index: {result['adr']['files']} ADRs, {result['docs']['files']} documents"]
    for group, key in (("adr", "ADR"), ("docs", "DOC")):
        for name in result[group]["missing"]:
            lines.append(f"  NOT INDEXED ({key}): {name}")
        for name in result[group]["broken"]:
            lines.append(f"  BROKEN LINK ({key}): {name}")
    for number in result["adr"]["gaps"]:
        lines.append(f"  ADR GAP: {number:04d}")
    for number in result["adr"]["duplicates"]:
        lines.append(f"  DUPLICATE ADR: {number:04d}")
    for name in result.get("examples", {}).get("unmentioned", []):
        lines.append(f"  UNDOCUMENTED EXAMPLE: {name}")
    for problem in result.get("frontMatter", {}).get("problems", []):
        lines.append(f"  ADR FRONT MATTER: {problem}")
    for problem in result.get("links", {}).get("problems", []):
        lines.append(f"  BROKEN LINK IN PROSE: {problem}")
    for problem in result.get("ciTools", {}).get("problems", []):
        lines.append(f"  GUARD NOT RUN BY CI: {problem}")
    lines.append("docs index: OK" if result["ok"] else "docs index: FAILED")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = check(args.root)
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else _format(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
