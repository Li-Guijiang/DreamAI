"""The session file stays bounded, matching what restore actually reads."""

from __future__ import annotations

import json
from pathlib import Path

from dream_ai.memory.persistent_session import MAX_RESTORED_TURNS, PersistentSessionMemory
from dream_ai.memory.storage import MAX_MEMORY_FILE_BYTES


def test_the_saved_file_holds_only_the_restorable_tail(tmp_path: Path) -> None:
    path = tmp_path / "session.json"
    memory = PersistentSessionMemory(file_path=path)

    for index in range(MAX_RESTORED_TURNS + 30):
        memory.append("user", f"第 {index} 轮提问")

    saved = json.loads(path.read_text(encoding="utf-8"))["messages"]

    assert len(saved) == MAX_RESTORED_TURNS
    assert saved[0]["content"] == "第 30 轮提问"
    assert saved[-1]["content"] == f"第 {MAX_RESTORED_TURNS + 29} 轮提问"


def test_an_old_large_file_is_replaced_by_the_bounded_tail(tmp_path: Path) -> None:
    # A file written by an older version can be larger than the read limit and
    # therefore invisible to restore; the next save must shrink it again.
    path = tmp_path / "session.json"
    huge = "x" * (MAX_MEMORY_FILE_BYTES + 1)
    path.write_text(json.dumps({"messages": [{"role": "user", "content": huge}]}), encoding="utf-8")

    memory = PersistentSessionMemory(file_path=path)
    memory.append("user", "重新开始")

    assert path.stat().st_size < MAX_MEMORY_FILE_BYTES
    # The oversized file was invisible to restore, so the in-memory history was
    # empty and only the new turn is saved.
    assert PersistentSessionMemory(file_path=path).messages() == [
        {"role": "user", "content": "重新开始"}
    ]


def test_recent_turns_survive_a_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "session.json"
    first = PersistentSessionMemory(file_path=path)
    for index in range(MAX_RESTORED_TURNS + 10):
        first.append("user", f"问题 {index}")

    restored = PersistentSessionMemory(file_path=path)
    saved = restored.messages()

    assert len(saved) == MAX_RESTORED_TURNS
    assert saved[-1]["content"] == f"问题 {MAX_RESTORED_TURNS + 9}"
