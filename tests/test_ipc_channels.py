"""IPC channels and the bridge surface must agree across the desktop process boundary."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web" / "tools"))

import check_ipc  # noqa: E402

PRELOAD = """const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("dreamDesktop", {
  window: {
    minimize: () => invoke("win:minimize"),
  },
  state: () => invoke("win:state"),
  onMaximized: (cb) => ipcRenderer.on("win:maximized", cb),
});
"""

MAIN = """const { ipcMain } = require("electron");
ipcMain.handle("win:minimize", () => {});
ipcMain.handle("win:state", () => ({}));
function notify(win) { win.webContents.send("win:maximized", true); }
"""


def make_tree(root: Path, preload: str = PRELOAD, main: str = MAIN) -> Path:
    electron = root / "desktop" / "electron"
    electron.mkdir(parents=True)
    (electron / "preload.js").write_text(preload, encoding="utf-8")
    (electron / "main.js").write_text(main, encoding="utf-8")
    return root


def test_a_consistent_pair_passes(tmp_path: Path) -> None:
    result = check_ipc.check(make_tree(tmp_path))

    assert result["ok"] is True, result["problems"]
    assert result["channels"] == 3


def test_an_invoked_channel_without_handler_is_reported(tmp_path: Path) -> None:
    root = make_tree(tmp_path, main=MAIN.replace('ipcMain.handle("win:state", () => ({}));', ""))

    result = check_ipc.check(root)

    assert result["ok"] is False
    assert any("win:state" in problem for problem in result["problems"])


def test_a_listener_without_emitter_is_reported(tmp_path: Path) -> None:
    root = make_tree(
        tmp_path, main=MAIN.replace('win.webContents.send("win:maximized", true);', "")
    )

    result = check_ipc.check(root)

    assert any("win:maximized" in problem for problem in result["problems"])


def test_a_missing_bridge_is_reported(tmp_path: Path) -> None:
    root = make_tree(tmp_path, preload="const x = 1;\n")

    result = check_ipc.check(root)

    assert any("bridge" in problem for problem in result["problems"])


def test_the_published_desktop_bridge_passes() -> None:
    root = Path(__file__).resolve().parent.parent

    result = check_ipc.check(root)

    assert result["ok"] is True, result["problems"]
    assert result["channels"] >= 30
    assert result["exposed"] >= 10
