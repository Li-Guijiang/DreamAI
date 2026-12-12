"""The tier map is operator input: malformed entries degrade, never crash."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.routing import (  # noqa: E402
    DEFAULT_KEY,
    MAX_TIER_ENTRIES,
    choose_model,
    describe_routing,
    parse_tier_map,
    unknown_targets,
)


def test_a_normal_map_is_parsed_and_lowercased():
    mapping = parse_tier_map("Light=model-a, DEEP = model-b, default = base")

    assert mapping == {"light": "model-a", "deep": "model-b", DEFAULT_KEY: "base"}


@pytest.mark.parametrize("raw", [None, 0, 3.5, [], {}, True, "", "   ", "nonsense", "="])
def test_junk_input_yields_an_empty_map(raw):
    assert parse_tier_map(raw) == {}


def test_an_overlong_map_is_capped():
    entries = ",".join(f"t{i}=m{i}" for i in range(MAX_TIER_ENTRIES + 20))

    assert len(parse_tier_map(entries)) == MAX_TIER_ENTRIES


def test_a_default_entry_wins_only_when_the_tier_is_absent():
    mapping = {"light": "small", DEFAULT_KEY: "base"}

    assert choose_model("light", "fallback", mapping) == "small"
    assert choose_model("deep", "fallback", mapping) == "base"
    assert choose_model("LIGHT", "fallback", mapping) == "small"
    assert choose_model("", "fallback", {}) == "fallback"


def test_unknown_targets_are_found_before_the_first_request():
    mapping = {"light": "known", "deep": "typo"}

    assert unknown_targets(mapping, {"known"}) == {"deep": "typo"}


def test_the_description_lists_every_override():
    text = describe_routing({"light": "a"}, "base")

    assert "base" in text and "light=a" in text
