"""Keep the written copy plain and formal.

Delivery documents and the CLI's user-facing lines must not use conversational
fillers, cutesy phrasing or pictographs. This guard catches regressions that a
code review easily misses, because a single symbol in one Markdown table looks
harmless on its own.

Read-only. Exits non-zero when a banned word or pictograph is found.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# Phrases that make delivered copy sound like a chatty consumer blog instead of
# an operator document. Kept as literal substrings so the check is predictable.
BANNED_WORDS = (
    "朋友",
    "保姆式",
    "保姆级",
    "保姆教程",
    "懒人版",
)

# Pictographs used as emphasis or status markers in prose. Terminal spinner
# frames and table alignment characters are deliberately not included: those
# are functional glyphs, not decorative emoji.
BANNED_PICTOGRAPHS = frozenset("⚠✅❌🎉💡🔔🚀📌❗😀😁😂🤣😊😍🤔👍👎🙏")

DOCUMENT_DIRS = ("docs",)
DOCUMENT_FILES = (
    "README.md",
    "CHANGELOG.md",
    "SECURITY.md",
    "desktop/README.md",
    "assets/README.md",
)
SOURCE_FILES = ("dream_ai/cli.py",)
# Frontend copy is checked for wording only. Status glyphs in the UI are
# deliberate design elements, not decorative emphasis in prose.
FRONTEND_DIRS = ("web/web", "desktop/electron")
FRONTEND_SUFFIXES = (".js", ".html")


def _documents(root: Path) -> list[Path]:
    paths: list[Path] = []
    for name in DOCUMENT_FILES:
        candidate = root / name
        if candidate.is_file():
            paths.append(candidate)
    for directory in DOCUMENT_DIRS:
        base = root / directory
        if base.is_dir():
            paths.extend(sorted(base.rglob("*.md")))
    for name in SOURCE_FILES:
        candidate = root / name
        if candidate.is_file():
            paths.append(candidate)
    return paths


def _frontend(root: Path) -> list[Path]:
    paths: list[Path] = []
    for directory in FRONTEND_DIRS:
        base = root / directory
        if not base.is_dir():
            continue
        for suffix in FRONTEND_SUFFIXES:
            paths.extend(sorted(base.rglob(f"*{suffix}")))
    return paths


def check(root: Path = ROOT) -> dict:
    findings: list[dict] = []
    documents = _documents(root)
    frontend = _frontend(root)
    for path in documents + frontend:
        text = path.read_text(encoding="utf-8")
        rel = str(path.relative_to(root))
        for word in BANNED_WORDS:
            for match in re.finditer(re.escape(word), text):
                line = text.count("\n", 0, match.start()) + 1
                findings.append({"file": rel, "line": line, "kind": "word", "value": word})
        if path in documents:
            for index, line_text in enumerate(text.splitlines(), start=1):
                for char in line_text:
                    if char in BANNED_PICTOGRAPHS:
                        findings.append(
                            {"file": rel, "line": index, "kind": "pictograph", "value": char}
                        )
    return {
        "files": len(documents) + len(frontend),
        "findings": findings,
        "ok": not findings,
    }


def _format(result: dict) -> str:
    lines = [f"copy: {result['files']} files checked"]
    for item in result["findings"]:
        lines.append(f"  {item['kind'].upper()}: {item['file']}:{item['line']} {item['value']}")
    lines.append("copy: OK" if result["ok"] else "copy: FAILED")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = check()
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else _format(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
