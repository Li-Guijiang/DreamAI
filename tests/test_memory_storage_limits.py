"""Memory files are small, local, and must not blow up on bad content."""

from __future__ import annotations

import json
from pathlib import Path

from dream_ai.memory.storage import MAX_MEMORY_FILE_BYTES, read_json, write_json_atomic


def test_a_missing_file_returns_the_default(tmp_path: Path):
    assert read_json(tmp_path / "session.json", {"fallback": True}) == {"fallback": True}


def test_a_round_trip_preserves_the_payload(tmp_path: Path):
    path = tmp_path / "session.json"

    write_json_atomic(path, {"messages": [{"role": "user", "content": "你好"}]})

    assert read_json(path, None) == {"messages": [{"role": "user", "content": "你好"}]}


def test_malformed_json_returns_the_default(tmp_path: Path):
    path = tmp_path / "session.json"
    path.write_text("{not json", encoding="utf-8")

    assert read_json(path, {"fallback": True}) == {"fallback": True}


def test_an_oversized_file_returns_the_default(tmp_path: Path):
    path = tmp_path / "session.json"
    path.write_bytes(b"x" * (MAX_MEMORY_FILE_BYTES + 1))

    assert read_json(path, {"fallback": True}) == {"fallback": True}


def test_a_failed_write_does_not_leave_a_temporary_file(tmp_path: Path):
    path = tmp_path / "session.json"

    try:
        write_json_atomic(path, {"bad": object()})
    except TypeError:
        pass
    else:
        raise AssertionError("an unserialisable payload must fail")

    assert not (tmp_path / "session.json.tmp").exists()


def test_non_finite_values_never_write_an_invalid_json_file(tmp_path):
    path = tmp_path / "session.json"
    write_json_atomic(path, {"ok": [1, 2]})

    for bad in (float("nan"), float("inf"), float("-inf")):
        try:
            write_json_atomic(path, {"bad": bad})
        except ValueError:
            pass
        else:
            raise AssertionError("non-finite values must be refused")

    # The last good snapshot survived every failed write.
    assert json.loads(path.read_text(encoding="utf-8")) == {"ok": [1, 2]}
    assert not (tmp_path / "session.json.tmp").exists()
