"""Guard local page links, anchors and the download manifest.

``check_assets`` covers versioned static files. This tool covers the other
things a browser can follow to a 404: a link to a page that is not in the
build, an ``#anchor`` whose target id was renamed, and a download manifest
whose file name disagrees with its own version.

All checks are read-only and fail CI when the published site would be broken.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from itertools import pairwise
from pathlib import Path

from check_assets import DEFAULT_ROOT
from check_assets import check as check_assets

LOCAL_PAGE = re.compile(r'(?:href|src)="(/[^"#?]+\.html)(?:[?#][^"]*)?"')
ANCHOR = re.compile(r'href="#([A-Za-z][A-Za-z0-9_-]*)"')
ID_ATTR = re.compile(r'\bid="([^"]+)"')
CSS_URL = re.compile(r'url\(\s*["\']?([^\)"\']+)["\']?\s*\)')
LANG = re.compile(r"<html[^>]*\blang=\"([^\"]+)\"", re.I)
TITLE = re.compile(r"<title>\s*\S", re.I)
DESCRIPTION = re.compile(r'<meta\s+name="description"\s+content="\s*\S', re.I)
BLANK_LINK = re.compile(r"<a\b[^>]*target=\"_blank\"[^>]*>", re.I)
NOOPENER = re.compile(r"\brel=\"[^\"]*\bnoopener\b", re.I)
IMG_TAG = re.compile(r"<img\b[^>]*>", re.I)
ALT_ATTR = re.compile(r"\balt\s*=", re.I)
SIZE_ATTR = re.compile(r"\b(?:width|height)\s*=", re.I)
INLINE_BLOCK = re.compile(r"<(script|style)\b(?![^>]*\bsrc\s*=)[^>]*>", re.I)
FORM_CONTROL = re.compile(r"<(input|textarea|select)\b([^>]*)>", re.I)
CONTROL_NAME = re.compile(r"\b(aria-label|aria-labelledby)\s*=", re.I)
CONTROL_ID = re.compile(r'\bid="([^"]+)"')
LABEL_FOR = re.compile(r'<label\b[^>]*\bfor="([^"]+)"', re.I)
# ``type=hidden`` and buttons that carry their own text need no label; an
# explicitly hidden control is not rendered for assistive tech either.
UNLABELLED_TYPES = re.compile(r'\btype="(hidden|submit|button|reset)"', re.I)
HIDDEN_ATTR = re.compile(r"(^|\s)hidden(\s|=|$)", re.I)
HEADING = re.compile(r"<h([1-6])\b", re.I)

#: "CONTENTS <span>09</span>" and the numbered entries beneath it.
TOC_COUNT = re.compile(r"CONTENTS\s*<span>(\d+)</span>", re.I)
TOC_ENTRY = re.compile(
    r'<a\s+href="#[^"]*"\s+class="is-active"|<a\s+href="#[^"]*"><span>\d{2}</span>', re.I
)
SW_CACHE = re.compile(r'const\s+CACHE\s*=\s*["\']dreamai-shell-v(\d+\.\d+\.\d+)["\']')
APP_VERSION = re.compile(r'^VERSION\s*=\s*"([^"]+)"', re.M)
PINNED_ASSET = re.compile(r'(?:"|\')(/[^"\']+\?v=\d+\.\d+\.\d+)(?:"|\')')
SHELL_LIST = re.compile(r"const\s+SHELL\s*=\s*\[(.*?)\]", re.S)
PAGE_PIN = re.compile(r'(?:href|src)="(/[^"?]+\?v=\d+\.\d+\.\d+)"')
SEMVER = re.compile(r"\d+\.\d+\.\d+")
SHA256 = re.compile(r"[0-9a-f]{64}")


def scan_page_links(root: Path) -> list[tuple[str, str]]:
    """(page, absolute local html path) for every navigation link."""
    links: list[tuple[str, str]] = []
    for page in sorted(root.glob("*.html")):
        for target in LOCAL_PAGE.findall(page.read_text(encoding="utf-8")):
            links.append((page.name, target))
    return links


def broken_page_links(root: Path, links: list[tuple[str, str]]) -> list[str]:
    """Links to pages that are not part of the build."""
    return sorted(
        f"{page}: {target}" for page, target in links if not (root / target.lstrip("/")).is_file()
    )


def broken_anchors(root: Path) -> list[str]:
    """In-page links whose target id no longer exists."""
    issues: list[str] = []
    for page in sorted(root.glob("*.html")):
        text = page.read_text(encoding="utf-8")
        ids = set(ID_ATTR.findall(text))
        for anchor in ANCHOR.findall(text):
            if anchor not in ids:
                issues.append(f"{page}: #{anchor}")
    return sorted(issues)


def css_issues(root: Path) -> list[str]:
    """Local files referenced from CSS that are not in the build.

    Data URLs, remote URLs and SVG fragment references ("%23" is an encoded
    '#') are not files and must not be reported as missing.
    """
    issues: list[str] = []
    css_dir = root / "assets" / "css"
    if not css_dir.is_dir():
        return issues
    for css in sorted(css_dir.glob("*.css")):
        for url in CSS_URL.findall(css.read_text(encoding="utf-8", errors="replace")):
            if url.startswith(("data:", "http://", "https://", "//", "#")) or "%23" in url:
                continue
            path = url.split("#", 1)[0].split("?", 1)[0]
            if not path:
                continue
            target = (css.parent / path).resolve()
            if not target.is_file() or not target.is_relative_to(root.resolve()):
                issues.append(f"{css.relative_to(root)}: {url}")
    return sorted(issues)


def metadata_issues(root: Path) -> list[str]:
    """Pages missing the metadata a published page should always carry."""
    issues: list[str] = []
    for page in sorted(root.glob("*.html")):
        text = page.read_text(encoding="utf-8")
        if not LANG.search(text):
            issues.append(f"{page.name}: missing html lang")
        if not TITLE.search(text):
            issues.append(f"{page.name}: missing title")
        if not DESCRIPTION.search(text):
            issues.append(f"{page.name}: missing description")
    return issues


def markup_issues(root: Path) -> list[str]:
    """Duplicate ids and new-window links without ``rel=noopener``."""
    issues: list[str] = []
    for page in sorted(root.glob("*.html")):
        text = page.read_text(encoding="utf-8")
        for name, count in Counter(ID_ATTR.findall(text)).items():
            if count > 1:
                issues.append(f"{page.name}: duplicate id #{name} ({count}x)")
        for tag in BLANK_LINK.findall(text):
            if not NOOPENER.search(tag):
                issues.append(f"{page.name}: target=_blank without rel=noopener")
        # Every image needs an alt attribute. An empty alt is a deliberate
        # "decorative" marker and is allowed; a missing one is a screen-reader
        # gap that no other check catches.
        for tag in IMG_TAG.findall(text):
            if not ALT_ATTR.search(tag):
                issues.append(f"{page.name}: <img> without alt attribute")
            # Without intrinsic dimensions the browser reserves no space and the
            # text below jumps once the image arrives (layout shift). The one
            # preview image shipped this way.
            if len(SIZE_ATTR.findall(tag)) < 2:
                issues.append(f"{page.name}: <img> without width and height")
        # The site's CSP has no 'unsafe-inline'. An inline <script> or <style>
        # would be blocked in production while working in a local preview that
        # relaxes the policy, so it must not reach the page.
        if INLINE_BLOCK.search(text):
            issues.append(f"{page.name}: inline <script> or <style> blocked by the CSP")
        # A text field with no accessible name is invisible to a screen reader.
        # An id alone only helps when a <label for=...> points at it, so accept
        # aria-label, aria-labelledby, or a matching label.
        labelled = set(LABEL_FOR.findall(text))
        for match in FORM_CONTROL.finditer(text):
            attrs = match.group(2)
            if UNLABELLED_TYPES.search(attrs) or HIDDEN_ATTR.search(attrs):
                continue
            if CONTROL_NAME.search(attrs):
                continue
            control_id = CONTROL_ID.search(attrs)
            if control_id and control_id.group(1) in labelled:
                continue
            issues.append(f"{page.name}: <{match.group(1).lower()}> has no accessible name")
        # A table of contents that announces "CONTENTS 09" while listing eight
        # entries is a stale label nobody reads until it is wrong.
        issues.extend(_toc_issues(page.name, text))
        issues.extend(_heading_issues(page.name, text))
    return sorted(issues)


def _heading_issues(page_name: str, text: str) -> list[str]:
    """One ``h1`` per page, and no skipped level in the outline.

    A screen reader announces the outline in order, so an ``h3`` that follows an
    ``h1`` reads as a subsection of nothing.
    """
    levels = [int(level) for level in HEADING.findall(text)]
    if not levels:
        return []
    issues: list[str] = []
    if levels.count(1) != 1:
        issues.append(f"{page_name}: expected exactly one <h1>, found {levels.count(1)}")
    for previous, current in pairwise(levels):
        if current > previous + 1:
            issues.append(f"{page_name}: <h{current}> follows <h{previous}> and skips a level")
            break
    return issues


def _toc_issues(page_name: str, text: str) -> list[str]:
    """The declared table-of-contents count must match the entries listed."""
    declared = TOC_COUNT.search(text)
    if not declared:
        return []
    entries = TOC_ENTRY.findall(text)
    if not entries:
        return []
    if int(declared.group(1)) != len(entries):
        return [
            f"{page_name}: table of contents says {declared.group(1)} "
            f"but lists {len(entries)} entries"
        ]
    return []


def sw_issues(root: Path) -> list[str]:
    """The offline shell must not be older than the server build.

    Browsers keep the old service worker until its cache name changes. If the
    app version moves forward without it, visitors keep receiving yesterday's
    HTML after a deployment. Installers must also stay out of the shell cache:
    they are large and would consume the whole storage quota.
    """
    sw = root / "sw.js"
    if not sw.is_file():
        return ["sw.js: missing"]
    body = sw.read_text(encoding="utf-8")
    if 'startsWith("/downloads/")' not in body:
        return ["sw.js: /downloads/ is not excluded from the cache"]
    match = SW_CACHE.search(body)
    if not match:
        return ["sw.js: CACHE constant is missing or not semantic"]
    config = root.parent / "app" / "config.py"
    if not config.is_file():
        config = root / "app" / "config.py"
    if not config.is_file():
        return []
    app_match = APP_VERSION.search(config.read_text(encoding="utf-8"))
    if not app_match:
        return ["config.py: VERSION is missing or not semantic"]

    def parts(value: str) -> tuple[int, int, int]:
        return tuple(int(piece) for piece in value.split("."))  # type: ignore[return-value]

    if parts(match.group(1)) < parts(app_match.group(1)):
        return [f"sw.js: cache v{match.group(1)} is older than app v{app_match.group(1)}"]
    return []


def sw_pin_issues(root: Path) -> list[str]:
    """Pre-cached asset pins must match the version served to browsers.

    A stale pin in sw.js installs the old file into the offline cache. Because
    the browser then answers from that cache, the mismatch is invisible in
    normal online testing and only shows up offline or after a bad deploy.
    """
    sw_path = root / "sw.js"
    if not sw_path.is_file():
        return []
    shell = SHELL_LIST.search(sw_path.read_text(encoding="utf-8"))
    if not shell:
        return []
    sw_pins: dict[str, set[str]] = {}
    for entry in PINNED_ASSET.findall(shell.group(1)):
        path, version = entry.split("?v=")
        sw_pins.setdefault(path, set()).add(version)

    page_pins: dict[str, set[str]] = {}
    for page in root.glob("*.html"):
        for entry in PAGE_PIN.findall(page.read_text(encoding="utf-8")):
            path, version = entry.split("?v=")
            page_pins.setdefault(path, set()).add(version)

    issues: list[str] = []
    for path, sw_versions in sorted(sw_pins.items()):
        served = page_pins.get(path)
        if not served:
            # Vendor files and images may be cached without being embedded in
            # a top-level page; only shared, pinned assets are comparable.
            continue
        if not (sw_versions & served):
            issues.append(
                f"sw.js: {path} pinned v{sorted(sw_versions)} but pages serve v{sorted(served)}"
            )
    return issues


def manifest_issues(root: Path) -> list[str]:
    """A download manifest that cannot describe a real, complete artefact.

    The installer itself is uploaded separately and is not expected in the
    repository; only the manifest's internal consistency is checked here.
    """
    path = root / "downloads" / "latest.json"
    if not path.is_file():
        return ["downloads/latest.json: missing"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        return [f"downloads/latest.json: unreadable ({type(exc).__name__})"]
    if not isinstance(data, dict):
        return ["downloads/latest.json: not an object"]

    issues: list[str] = []
    version = str(data.get("version", ""))
    if not SEMVER.fullmatch(version):
        issues.append("version: expected three numeric components")
    name = str(data.get("file", ""))
    if version not in name:
        issues.append("file: name does not contain the manifest version")
    if not SHA256.fullmatch(str(data.get("sha256", ""))):
        issues.append("sha256: expected 64 lowercase hex characters")
    size = data.get("size")
    if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
        issues.append("size: expected a positive integer")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(data.get("date", ""))):
        issues.append("date: expected YYYY-MM-DD")
    return issues


def sandbox_issues(root: Path) -> list[str]:
    """The artifact preview renders model output; it must stay origin-isolated.

    ``allow-same-origin`` combined with ``allow-scripts`` would let previewed
    content read the page's localStorage, which holds the visitor's BYOK key.
    Forms and modals are not needed by any preview and only widen the surface.
    """
    issues: list[str] = []
    forbidden = ("allow-same-origin", "allow-forms", "allow-modals", "allow-popups")
    for page in sorted(root.glob("*.html")):
        markup = page.read_text(encoding="utf-8")
        for match in re.finditer(r"<iframe\b[^>]*>", markup, re.I):
            tag = match.group(0)
            if "canvasFrame" not in tag:
                continue
            sandbox = re.search(r'sandbox\s*=\s*"([^"]*)"', tag, re.I)
            if not sandbox:
                issues.append(f"{page.name}: preview iframe has no sandbox")
                continue
            tokens = sandbox.group(1).lower().split()
            if "allow-scripts" not in tokens:
                issues.append(f"{page.name}: preview iframe cannot run scripts")
            for bad in forbidden:
                if bad in tokens:
                    issues.append(f"{page.name}: preview iframe allows {bad}")
    return issues


def check_site(root: Path) -> dict:
    """Machine-readable result for the whole published site."""
    assets = check_assets(root)
    links = scan_page_links(root)
    issues = {
        "missing": assets["issues"]["missing"],
        "conflicts": assets["issues"]["conflicts"],
        "unversioned": assets["issues"]["unversioned"],
        "brokenPages": broken_page_links(root, links),
        "brokenAnchors": broken_anchors(root),
        "css": css_issues(root),
        "metadata": metadata_issues(root),
        "markup": markup_issues(root),
        "serviceWorker": sw_issues(root),
        "serviceWorkerPins": sw_pin_issues(root),
        "manifest": manifest_issues(root),
        "sandbox": sandbox_issues(root),
    }
    hard = (
        "missing",
        "conflicts",
        "brokenPages",
        "brokenAnchors",
        "css",
        "metadata",
        "markup",
        "serviceWorker",
        "serviceWorkerPins",
        "manifest",
        "sandbox",
    )
    return {
        "pages": assets["pages"],
        "assetReferences": assets["references"],
        "pageLinks": len(links),
        "issues": issues,
        "ok": not any(issues[key] for key in hard),
    }


def _format(result: dict) -> str:
    lines = [
        f"site: {result['pages']} pages, "
        f"{result['assetReferences']} assets, {result['pageLinks']} page links"
    ]
    for key, label in (
        ("missing", "MISSING ASSET"),
        ("conflicts", "VERSION CONFLICT"),
        ("brokenPages", "BROKEN PAGE LINK"),
        ("brokenAnchors", "BROKEN ANCHOR"),
        ("css", "MISSING CSS ASSET"),
        ("metadata", "MISSING METADATA"),
        ("markup", "BAD MARKUP"),
        ("serviceWorker", "STALE SERVICE WORKER"),
        ("serviceWorkerPins", "SERVICE WORKER PIN DRIFT"),
        ("manifest", "BAD MANIFEST"),
        ("sandbox", "UNSAFE PREVIEW SANDBOX"),
        ("unversioned", "unversioned (warning)"),
    ):
        for item in result["issues"][key]:
            lines.append(f"  {label}: {item}")
    lines.append("site: OK" if result["ok"] else "site: FAILED")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if not args.root.is_dir():
        print(f"site: root not found: {args.root}", file=sys.stderr)
        return 2

    result = check_site(args.root)
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else _format(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
