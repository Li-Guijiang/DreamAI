"""Check that literal class selectors used by scripts are declared somewhere.

``check_dom_refs`` covers ``#id`` selectors. A class selector can rot just as
silently: after a rename the script's guard clause returns and the feature
never runs, while the static HTML still looks correct.

A class counts as declared when it appears in page markup, in a script-created
element (``el("div", { class: "..." })``), in a ``classList`` call, or in a
``className`` assignment.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SITE = ROOT / "web" / "web"

QUERY_CLASS = re.compile(r"""querySelector(?:All)?\(\s*["']\.([A-Za-z][\w-]*)""")
HTML_CLASS = re.compile(r'class=["\']([^"\']+)["\']')
EL_CLASS = re.compile(r"""class:\s*["']([^"']+)["']""")
# ``el("div", { class: `session${...}` })`` builds a conditional class name;
# the literal prefix still declares a real class.
TEMPLATE_CLASS = re.compile(r"class:\s*`([A-Za-z][\w-]*)")
CLASS_LIST = re.compile(r"""classList\.(?:add|remove|toggle)\(\s*["']([\w-]+)""")
CLASS_NAME = re.compile(r"""className\s*=\s*["']([\w -]+)["']""")


def check(site: Path = SITE) -> dict:
    scripts = site / "assets" / "js"
    if not scripts.is_dir():
        return {"ok": False, "problems": ["script directory is missing"], "files": 0}

    declared: set[str] = set()
    sources = list(site.glob("*.html")) + sorted(scripts.glob("*.js"))
    for source in sources:
        text = source.read_text(encoding="utf-8")
        for pattern in (HTML_CLASS, EL_CLASS, TEMPLATE_CLASS, CLASS_LIST, CLASS_NAME):
            for group in pattern.findall(text):
                declared.update(group.split())

    refs: dict[str, set[str]] = {}
    for script in sorted(scripts.glob("*.js")):
        found = set(QUERY_CLASS.findall(script.read_text(encoding="utf-8")))
        if found:
            refs[script.name] = found

    problems = [
        f"{script}: .{name}"
        for name in sorted({n for names in refs.values() for n in names})
        if name not in declared
        for script in sorted(s for s, names in refs.items() if name in names)
    ]
    return {
        "ok": not problems,
        "problems": problems,
        "files": len(refs),
        "declared": len(declared),
        "references": sum(len(v) for v in refs.values()),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    site = args.root / "web" / "web"
    result = check(site)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"class refs: {result['references']} selectors across {result['files']} scripts")
        for item in result["problems"]:
            print(f"  UNRESOLVED CLASS: {item}")
        print("class refs: OK" if result["ok"] else "class refs: FAILED")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
