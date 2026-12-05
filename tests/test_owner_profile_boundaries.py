"""A hand-edited dossier must not inject arbitrary text into the prompt."""

from __future__ import annotations

from dream_ai.owner_profile import MAX_AGE, MAX_NOTE_CHARS, MAX_NOTES, OwnerProfile


def test_an_absurd_age_is_clamped():
    profile = OwnerProfile.from_dict({"age": 999999})

    assert profile.age == MAX_AGE


def test_a_negative_age_becomes_zero():
    assert OwnerProfile.from_dict({"age": -5}).age == 0


def test_an_unparseable_age_becomes_zero():
    assert OwnerProfile.from_dict({"age": "many"}).age == 0


def test_notes_are_capped_in_count():
    profile = OwnerProfile.from_dict({"notes": [f"note {n}" for n in range(MAX_NOTES + 50)]})

    assert len(profile.notes) == MAX_NOTES
    assert profile.notes[-1] == f"note {MAX_NOTES + 49}"


def test_notes_are_capped_in_length():
    profile = OwnerProfile.from_dict({"notes": ["x" * (MAX_NOTE_CHARS + 500)]})

    assert len(profile.notes[0]) == MAX_NOTE_CHARS


def test_blank_parts_are_dropped():
    profile = OwnerProfile.from_dict({"interests": ["  ", "reading", "", "  chess  "]})

    assert profile.interests == ["reading", "chess"]


def test_a_wrong_type_is_ignored():
    profile = OwnerProfile.from_dict({"notes": "not a list", "age": None})

    assert profile.notes == []
    assert profile.age == 0


def test_a_non_mapping_payload_yields_an_empty_profile():
    profile = OwnerProfile.from_dict(["not", "a", "dict"])

    assert profile == OwnerProfile()


def test_every_prompt_list_is_capped_not_only_notes():
    raw = {
        "interests": [f"i{n}" for n in range(MAX_NOTES + 50)],
        "situation": ["x" * (MAX_NOTE_CHARS + 500)],
    }

    profile = OwnerProfile.from_dict(raw)

    assert len(profile.interests) == MAX_NOTES
    assert len(profile.situation[0]) == MAX_NOTE_CHARS


def test_strings_are_trimmed():
    profile = OwnerProfile.from_dict({"name": "  李贵江  ", "gender": " 男 "})

    assert profile.name == "李贵江"
    assert profile.gender == "男"
