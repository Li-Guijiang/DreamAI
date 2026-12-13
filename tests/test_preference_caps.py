"""Remembered preferences are paid for on every request: the caps matter."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dream_ai.exceptions import DreamAIError  # noqa: E402
from dream_ai.memory.preferences import PreferenceMemory  # noqa: E402


def test_a_note_is_stored_and_rendered():
    memory = PreferenceMemory()
    memory.remember("  喜欢   简洁的回答 ")

    assert memory.list() == ["喜欢 简洁的回答"]
    assert "喜欢 简洁的回答" in memory.system_context()


def test_a_duplicate_is_ignored():
    memory = PreferenceMemory()
    memory.remember("同一句话")
    memory.remember("同一句话")

    assert memory.list() == ["同一句话"]


@pytest.mark.parametrize("value", ["", "   ", None, 0, 3.5, [], {}])
def test_blank_or_non_text_input_is_refused_with_our_error(value):
    memory = PreferenceMemory()

    with pytest.raises(DreamAIError):
        memory.remember(value)


def test_a_note_is_clipped_to_the_character_cap():
    memory = PreferenceMemory()
    memory.remember("长" * (PreferenceMemory.MAX_NOTE_CHARS + 500))

    assert len(memory.list()[0]) == PreferenceMemory.MAX_NOTE_CHARS


def test_the_note_count_is_capped_with_an_actionable_message():
    memory = PreferenceMemory()
    for index in range(PreferenceMemory.MAX_NOTES):
        memory.remember(f"第 {index} 条")

    with pytest.raises(DreamAIError) as caught:
        memory.remember("超出一条")

    assert str(PreferenceMemory.MAX_NOTES) in str(caught.value)


def test_forget_clears_everything_and_the_context():
    memory = PreferenceMemory()
    memory.remember("一条")
    memory.forget()

    assert memory.list() == []
    assert memory.system_context() == ""


def test_notes_persist_to_disk(tmp_path: Path):
    path = tmp_path / "preferences.json"
    first = PreferenceMemory(path)
    first.remember("持久化")

    assert PreferenceMemory(path).list() == ["持久化"]
