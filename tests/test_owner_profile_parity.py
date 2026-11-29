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
