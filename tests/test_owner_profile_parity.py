"""The dossier is parsed identically by the CLI and the web server."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app import owner_store as web_store  # noqa: E402

from dream_ai import owner_profile as local_store  # noqa: E402

PAYLOADS = (
    {},
    {"age": 42, "name": " 李 "},
    {"age": -5},
    {"age": 999999},
    {"age": "many"},
    {"notes": ["x" * 2000] * 200},
    {"interests": ["  ", "reading", " chess "]},
    {"notes": "not a list"},
)


@pytest.mark.parametrize("payload", PAYLOADS)
def test_both_parsers_produce_the_same_dict(payload):
    local = local_store.OwnerProfile.from_dict(payload).to_dict()
    web = web_store.OwnerProfile.from_dict(payload).to_dict()

    assert local == web


def test_the_limits_are_identical():
    assert local_store.MAX_AGE == web_store.MAX_AGE
    assert local_store.MAX_NOTES == web_store.MAX_NOTES
    assert local_store.MAX_NOTE_CHARS == web_store.MAX_NOTE_CHARS


def test_the_profile_size_limit_is_identical():
    assert local_store.MAX_PROFILE_BYTES == web_store.MAX_PROFILE_BYTES


def test_an_oversized_profile_is_ignored_on_both_sides(monkeypatch, tmp_path):
    path = tmp_path / "owner-profile.json"
    path.write_text("x" * (local_store.MAX_PROFILE_BYTES + 1), encoding="utf-8")
    monkeypatch.setenv("DREAMAI_OWNER_PROFILE", str(path))

    assert local_store.load_profile() is None
    assert web_store.load_profile() is None


@pytest.mark.parametrize("age", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_ages_are_zero_on_both_sides(age):
    # int(float("inf")) raises OverflowError, which the old except clause
    # did not catch, so a hand-edited dossier could abort profile loading.
    assert local_store.OwnerProfile.from_dict({"age": age}).age == 0
    assert web_store.OwnerProfile.from_dict({"age": age}).age == 0
