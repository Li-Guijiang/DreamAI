"""Snapshot persistence is the only durable state: classification matters."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.state_store import (  # noqa: E402
    MAX_SNAPSHOT_BYTES,
    SNAPSHOT_VERSION,
    describe_snapshot,
    load_snapshot,
    save_snapshot,
)


def test_a_saved_snapshot_round_trips(tmp_path: Path):
    path = tmp_path / "state.json"

    assert save_snapshot(path, {"daily": {"count": 3}}) is True
    loaded = load_snapshot(path)

    # The loader unwraps the envelope: callers get their counters back.
    assert loaded == {"daily": {"count": 3}}
    envelope = json.loads(path.read_text(encoding="utf-8"))
    assert envelope["version"] == SNAPSHOT_VERSION
    assert envelope["checksum"]


def test_a_missing_file_loads_as_none(tmp_path: Path):
    assert load_snapshot(tmp_path / "absent.json") is None
    assert load_snapshot(None) is None


@pytest.mark.parametrize("raw", ["", "not json", "[]", "null", '{"version": 999}', "{bad json}"])
def test_a_damaged_file_loads_as_none(tmp_path: Path, raw: str):
    path = tmp_path / "state.json"
    path.write_text(raw, encoding="utf-8")

    assert load_snapshot(path) is None


def test_an_oversized_file_is_refused(tmp_path: Path):
    path = tmp_path / "state.json"
    path.write_text("x" * (MAX_SNAPSHOT_BYTES + 1), encoding="utf-8")

    assert load_snapshot(path) is None
    assert describe_snapshot(path) == "oversized"


def test_a_snapshot_is_written_atomically(tmp_path: Path):
    path = tmp_path / "state.json"

    save_snapshot(path, {"daily": {"count": 1}})

    assert not path.with_name(path.name + ".tmp").exists()
    assert json.loads(path.read_text(encoding="utf-8"))["version"] == SNAPSHOT_VERSION


def test_describe_distinguishes_absent_from_corrupt(tmp_path: Path):
    absent = tmp_path / "absent.json"
    assert describe_snapshot(absent) == "absent"

    corrupt = tmp_path / "corrupt.json"
    corrupt.write_text("not json", encoding="utf-8")
    assert describe_snapshot(corrupt) in {"corrupt", "empty"}

    valid = tmp_path / "valid.json"
    save_snapshot(valid, {"daily": {}})
    assert describe_snapshot(valid) == "valid"
