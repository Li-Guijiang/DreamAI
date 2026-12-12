"""Check that every CSS variable used by the site is actually defined.

A ``var(--missing)`` reference is not a build error: the browser silently drops
the declaration. In a dark/light themed site that can leave a popover
transparent or text invisible, and nobody notices until a screenshot is taken.

Variables injected at runtime by JavaScript are legitimate, so they are
collected from ``setProperty("--name", ...)`` calls and allowed.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CSS_DIR = ROOT / "web" / "web" / "assets" / "css"
JS_DIR = ROOT / "web" / "web" / "assets" / "js"

DEFINE = re.compile(r"(?<![\w-])(--[a-zA-Z0-9-]+)\s*:")
REFERENCE = re.compile(r"var\(\s*(--[a-zA-Z0-9-]+)")
RUNTIME = re.compile(r"""setProperty\(\s*["'](--[a-zA-Z0-9-]+)["']""")


def check(root: Path = ROOT) -> dict:
    css_dir = root / "web" / "web" / "assets" / "css"
    js_dir = root / "web" / "web" / "assets" / "js"
    if not css_dir.is_dir():
        return {"ok": False, "problems": ["css directory is missing"], "files": 0}

    files = sorted(css_dir.glob("*.css"))
    defined: set[str] = set()
    used: dict[str, set[str]] = {}
    for path in files:
        text = path.read_text(encoding="utf-8")
        defined.update(DEFINE.findall(text))
        for name in REFERENCE.findall(text):
            used.setdefault(name, set()).add(path.name)

    runtime: set[str] = set()
    for path in js_dir.glob("*.js"):
        runtime.update(RUNTIME.findall(path.read_text(encoding="utf-8")))

    problems = [
        f"{name} used in {', '.join(sorted(pages))} but never defined or set at runtime"
        for name, pages in sorted(used.items())
        if name not in defined and name not in runtime
    ]
    return {
        "ok": not problems,
        "problems": problems,
        "files": len(files),
        "defined": len(defined),
        "used": len(used),
        "runtime": len(runtime),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = check(args.root)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(
            f"css variables: {result['files']} files, {result['defined']} defined, {result['used']} used"
        )
        for problem in result["problems"]:
            print(f"  UNDEFINED CSS VARIABLE: {problem}")
        print("css variables: OK" if result["ok"] else "css variables: FAILED")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
