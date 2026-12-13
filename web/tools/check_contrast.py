"""Check WCAG contrast for every theme block in the site's stylesheets.

Colour tokens are the one part of the stylesheet nobody can review by reading:
``--text-3: #767e90`` looks harmless, but on a card surface it is 4.22:1, below
the 4.5:1 WCAG AA floor for body text. Several tokens were in that state across
three separate stylesheets, each with its own ``:root`` palette.

The guard reads every ``:root`` and ``html[data-theme="light"]`` block, pairs
text tokens with the surfaces they sit on, and fails below the floor. Decorative
tokens only need 3:1, which is the graphical-object threshold.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

TEXT_TOKENS = ("text", "text-2", "text-3", "danger", "accent")
GRAPHIC_TOKENS = ("teal", "violet", "rose", "gold")
BACKGROUNDS = ("bg", "bg-2", "surface", "surface-2")
TEXT_MINIMUM = 4.5
GRAPHIC_MINIMUM = 3.0

THEMES = (
    (":root", re.compile(r"(?<![\w-]):root\s*\{(.*?)\}", re.S)),
    ('html[data-theme="light"]', re.compile(r'html\[data-theme="light"\]\s*\{(.*?)\}', re.S)),
)
TOKEN = re.compile(r"--([\w-]+)\s*:\s*([^;]+);")
HEX = re.compile(r"#([0-9a-fA-F]{3,8})")


def _rgb(value: str) -> tuple[int, int, int] | None:
    match = HEX.search(value or "")
    if not match:
        return None
    digits = match.group(1)
    if len(digits) == 3:
        digits = "".join(channel * 2 for channel in digits)
    if len(digits) not in (6, 8):
        return None
    return (int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16))


def _luminance(color: tuple[int, int, int]) -> float:
    channels = []
    for raw in color:
        value = raw / 255
        channels.append(value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast(foreground: str, background: str) -> float | None:
    first, second = _rgb(foreground), _rgb(background)
    if not first or not second:
        return None
    lighter, darker = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def check_stylesheet(path: Path) -> tuple[list[str], int]:
    source = path.read_text(encoding="utf-8")
    problems: list[str] = []
    checked = 0
    for name, pattern in THEMES:
        for match in pattern.finditer(source):
            tokens = dict(TOKEN.findall(match.group(1)))
            for token in TEXT_TOKENS:
                for background in BACKGROUNDS:
                    if token not in tokens or background not in tokens:
                        continue
                    value = contrast(tokens[token], tokens[background])
                    if value is None:
                        continue
                    checked += 1
                    if value < TEXT_MINIMUM:
                        problems.append(
                            f"{path.name} {name}: --{token} on --{background} is "
                            f"{value:.2f}:1 (needs {TEXT_MINIMUM})"
                        )
            for token in GRAPHIC_TOKENS:
                value = contrast(tokens.get(token, ""), tokens.get("bg", ""))
                if value is None:
                    continue
                checked += 1
                if value < GRAPHIC_MINIMUM:
                    problems.append(
                        f"{path.name} {name}: --{token} on --bg is {value:.2f}:1 "
                        f"(needs {GRAPHIC_MINIMUM} for graphics)"
                    )
    return problems, checked


def check(root: Path = ROOT) -> dict:
    directory = root / "web" / "web" / "assets" / "css"
    if not directory.is_dir():
        return {"ok": False, "problems": ["css directory is missing"], "pairs": 0}

    problems: list[str] = []
    checked = 0
    files = sorted(directory.glob("*.css"))
    for path in files:
        found, count = check_stylesheet(path)
        problems.extend(found)
        checked += count
    return {"ok": not problems, "problems": problems, "pairs": checked, "files": len(files)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = check(args.root)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"contrast: {result['pairs']} token pairs across {result['files']} stylesheets")
        for problem in result["problems"]:
            print(f"  LOW CONTRAST: {problem}")
        print("contrast: OK" if result["ok"] else "contrast: FAILED")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
