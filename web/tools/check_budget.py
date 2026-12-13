"""Keep the shipped static assets inside an explicit byte budget.

Every file here is downloaded by every first-time visitor, and the site is served
from a single small host. Nothing in the build stops a stylesheet from doubling,
so the budget is declared here and checked in CI.

Budget values are the current sizes plus room to grow, recorded with the date
they were set. Raising one is a deliberate edit, which is the point.
"""

from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# Bytes. Snapshot 2026-12-13.
BUDGETS = {
    "css_total": 250 * 1024,
    "js_total": 250 * 1024,
    # Third-party libraries under assets/vendor are pre-cached too. They were
    # outside every budget, which is where the largest single file now lives.
    "vendor_total": 180 * 1024,
    "html_page": 64 * 1024,
    "file": 200 * 1024,
}
GZIP_LIMIT_RATIO = 0.42  # a text asset that barely compresses has been inlined with data


def _gzip_size(data: bytes) -> int:
    return len(gzip.compress(data, compresslevel=9))


def check(root: Path = ROOT) -> dict:
    site = root / "web" / "web"
    if not site.is_dir():
        return {"ok": False, "problems": ["web/web is missing"], "files": 0}

    problems: list[str] = []
    groups = {
        "css": list((site / "assets" / "css").glob("*.css")),
        "js": list((site / "assets" / "js").glob("*.js")),
        "vendor": [
            path
            for path in (site / "assets" / "vendor").glob("*")
            if path.suffix in (".js", ".css")
        ],
    }
    totals: dict[str, int] = {}

    for kind, files in groups.items():
        total = 0
        for path in files:
            size = path.stat().st_size
            total += size
            if size > BUDGETS["file"]:
                problems.append(
                    f"{kind}: {path.name} is {size // 1024} KB (limit {BUDGETS['file'] // 1024})"
                )
            compressed = _gzip_size(path.read_bytes())
            if size > 4096 and compressed / size > 0.9:
                problems.append(
                    f"{kind}: {path.name} barely compresses ({compressed * 100 // size}%)"
                )
        totals[kind] = total
        limit = BUDGETS[f"{kind}_total"]
        if total > limit:
            problems.append(f"{kind}: total {total // 1024} KB exceeds {limit // 1024} KB")

    pages = list(site.glob("*.html"))
    for page in pages:
        size = page.stat().st_size
        if size > BUDGETS["html_page"]:
            problems.append(
                f"html: {page.name} is {size // 1024} KB (limit {BUDGETS['html_page'] // 1024})"
            )

    return {
        "ok": not problems,
        "problems": problems,
        "files": sum(len(files) for files in groups.values()) + len(pages),
        "css": totals.get("css", 0),
        "js": totals.get("js", 0),
        "vendor": totals.get("vendor", 0),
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
            f"budget: {result['files']} files, css {result['css'] / 1024:.1f} KB, "
            f"js {result['js'] / 1024:.1f} KB, vendor {result['vendor'] / 1024:.1f} KB"
        )
        for problem in result["problems"]:
            print(f"  OVER BUDGET: {problem}")
        print("budget: OK" if result["ok"] else "budget: FAILED")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
