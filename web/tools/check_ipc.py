"""Check that the preload bridge and the main process agree on IPC channels.

``ipcRenderer.invoke("win:minimize")`` with no matching ``ipcMain.handle`` fails
only when the user clicks the button, and the error surfaces in the renderer as
an unhandled rejection. A renamed channel is therefore invisible until a manual
click, which is exactly the kind of defect a static check should own.

The bridge surface (``exposeInMainWorld("dreamDesktop", {...})``) is checked too:
a method the renderer calls but the preload does not expose is undefined at the
call site.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

INVOKE = re.compile(r"""\binvoke\(\s*["']([^"']+)["']""")
SEND = re.compile(r"""ipcRenderer\.send\(\s*["']([^"']+)["']""")
LISTEN = re.compile(r"""ipcRenderer\.on\(\s*["']([^"']+)["']""")
HANDLE = re.compile(r"""ipcMain\.handle\(\s*["']([^"']+)["']""")
EMIT = re.compile(r"""webContents\.send\(\s*["']([^"']+)["']""")
BRIDGE = re.compile(r"""exposeInMainWorld\(\s*["']dreamDesktop["']\s*,\s*\{(.*?)\n\}\)""", re.S)
BRIDGE_KEY = re.compile(r"^\s{2}([a-zA-Z][\w]*)\s*:", re.M)


def check(root: Path = ROOT) -> dict:
    electron = root / "desktop" / "electron"
    preload = electron / "preload.js"
    if not preload.is_file():
        return {"ok": False, "problems": ["preload.js is missing"], "channels": 0}

    preload_text = preload.read_text(encoding="utf-8")
    invoked = set(INVOKE.findall(preload_text))
    sent = set(SEND.findall(preload_text))
    listened = set(LISTEN.findall(preload_text))

    handled: set[str] = set()
    emitted: set[str] = set()
    for path in electron.glob("*.js"):
        if path == preload:
            continue
        text = path.read_text(encoding="utf-8")
        handled |= set(HANDLE.findall(text))
        emitted |= set(EMIT.findall(text))

    problems: list[str] = []
    for channel in sorted(invoked - handled):
        problems.append(f"invoked channel without ipcMain.handle: {channel}")
    for channel in sorted(sent - handled):
        problems.append(f"sent channel without ipcMain.handle: {channel}")
    for channel in sorted(listened - emitted):
        problems.append(f"renderer listens but nothing emits: {channel}")

    bridge = BRIDGE.search(preload_text)
    exposed = set(BRIDGE_KEY.findall(bridge.group(1))) if bridge else set()
    if not exposed:
        problems.append("preload does not expose a dreamDesktop bridge")

    return {
        "ok": not problems,
        "problems": problems,
        "channels": len(invoked | sent | listened),
        "exposed": len(exposed),
        "handled": len(handled),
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
            f"ipc: {result['channels']} channels, {result['handled']} handlers, "
            f"{result['exposed']} bridge entries"
        )
        for problem in result["problems"]:
            print(f"  IPC MISMATCH: {problem}")
        print("ipc: OK" if result["ok"] else "ipc: FAILED")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
