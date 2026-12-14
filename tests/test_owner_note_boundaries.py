"""Owner profile helpers must not crash on a malformed command payload."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.owner_store import append_note as web_append_note  # noqa: E402
from app.owner_store import mask_contacts as web_mask_contacts  # noqa: E402

from dream_ai.owner_profile import append_note as cli_append_note  # noqa: E402

ODD = [None, 0, -1, 3.5, float("nan"), True, [], {}, "x", "  ", "\x00"]


@pytest.mark.parametrize("value", ODD)
def test_web_append_note_accepts_anything(value):
    _profile, note = web_append_note(value)

    assert isinstance(note, str)


@pytest.mark.parametrize("value", ODD)
def test_cli_append_note_accepts_anything(value):
    _profile, note = cli_append_note(value)

    assert isinstance(note, str)


@pytest.mark.parametrize("value", ODD)
def test_mask_contacts_accepts_anything(value):
    assert isinstance(web_mask_contacts(value), str)


def test_a_note_is_normalised():
    _profile, note = web_append_note("  喜欢  简洁的  回答 ")

    assert note == "喜欢 简洁的 回答"


def test_a_duplicate_note_is_not_added(tmp_path: Path, monkeypatch):
    import app.owner_store as store

    monkeypatch.setattr(store, "profile_path", lambda: tmp_path / "profile.json")
    first, note = store.append_note("同一条")
    second, duplicated = store.append_note("同一条")

    assert note == duplicated == "同一条"
    assert first.notes == second.notes
