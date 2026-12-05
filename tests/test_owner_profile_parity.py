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


def test_wechat_alone_is_rendered_on_both_surfaces():
    local = local_store.OwnerProfile(wechat="wxid_only")
    web = web_store.OwnerProfile(wechat="wxid_only")

    for rendered in (local_store.render_profile(local), web_store.render_profile(web)):
        assert "微信 wxid_only" in rendered
    assert local_store.render_profile(local) == web_store.render_profile(web)


def test_prompt_lists_are_capped_identically():
    raw = {
        "interests": [f"i{n}" for n in range(200)],
        "situation": ["x" * 4000],
        "notes": ["n" * 4000],
    }

    local = local_store.OwnerProfile.from_dict(raw).to_dict()
    web = web_store.OwnerProfile.from_dict(raw).to_dict()

    assert local == web
    assert len(local["interests"]) == local_store.MAX_NOTES
    assert len(local["situation"][0]) == local_store.MAX_NOTE_CHARS


@pytest.mark.parametrize("age", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_ages_are_zero_on_both_sides(age):
    # int(float("inf")) raises OverflowError, which the old except clause
    # did not catch, so a hand-edited dossier could abort profile loading.
    assert local_store.OwnerProfile.from_dict({"age": age}).age == 0
    assert web_store.OwnerProfile.from_dict({"age": age}).age == 0
