"""Model-per-tier mapping must be forgiving about bad configuration."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.routing import (  # noqa: E402
    MAX_TIER_ENTRIES,
    MAX_TIER_KEY_CHARS,
    MAX_TIER_MODEL_CHARS,
    choose_model,
    parse_tier_map,
)


def test_parses_pairs_and_trims():
    assert parse_tier_map(" light=glm-4-flash , deep=deepseek-reasoner ") == {
        "light": "glm-4-flash",
        "deep": "deepseek-reasoner",
    }


def test_ignores_malformed_entries():
    # 空模型、空键、缺等号全部丢弃，只留合法的一对。
    assert parse_tier_map("light=,=x,,deep") == {}
    assert parse_tier_map("light=cheap,broken,deep=") == {"light": "cheap"}


def test_empty_config_is_empty_map():
    assert parse_tier_map("") == {}


def test_unknown_tier_uses_the_default():
    mapping = {"light": "cheap"}

    assert choose_model("deep", "default", mapping) == "default"
    assert choose_model("light", "default", mapping) == "cheap"


def test_empty_default_never_returns_none():
    assert choose_model("deep", "", {}) == ""


def test_a_default_entry_catches_every_unmapped_tier():
    from app.routing import choose_model

    mapping = {"light": "cheap", "default": "steady"}

    assert choose_model("light", "site", mapping) == "cheap"
    assert choose_model("deep", "site", mapping) == "steady"
    assert choose_model("", "site", mapping) == "steady"


def test_a_mapping_without_a_default_leaves_the_site_model_alone():
    from app.routing import choose_model

    assert choose_model("deep", "site", {"light": "cheap"}) == "site"


def test_a_tier_is_matched_regardless_of_capitalisation():
    from app.routing import choose_model

    assert choose_model("DEEP", "site", {"deep": "expensive"}) == "expensive"


def test_the_startup_line_names_the_default_and_the_overrides():
    from app.routing import describe_routing

    line = describe_routing({"light": "cheap", "deep": "expensive"}, "site")

    assert "site" in line
    assert "light=cheap" in line
    assert "deep=expensive" in line


def test_an_empty_map_says_every_tier_uses_one_model():
    from app.routing import describe_routing

    assert describe_routing({}, "site") == "routing: every tier uses site"


def test_a_huge_tier_map_is_bounded():
    raw = ",".join(f"tier{i}=model{i}" for i in range(MAX_TIER_ENTRIES + 50))

    assert len(parse_tier_map(raw)) == MAX_TIER_ENTRIES


def test_oversized_tier_names_are_ignored():
    raw = (
        f"{'t' * (MAX_TIER_KEY_CHARS + 1)}=model,"
        f"light={'m' * (MAX_TIER_MODEL_CHARS + 1)},"
        "deep=reasoner"
    )

    assert parse_tier_map(raw) == {"deep": "reasoner"}


def test_a_typo_in_the_map_is_found_before_it_is_used():
    from app.routing import unknown_targets

    mapping = {"light": "glm-4-flash", "deep": "deepsek-reasoner"}

    assert unknown_targets(mapping, {"glm-4-flash"}) == {"deep": "deepsek-reasoner"}


@pytest.mark.parametrize("raw", [None, 123, ["a"], {"deep": "m"}])
def test_a_non_string_tier_map_is_treated_as_empty(raw):
    # (raw or "").split(",") raised AttributeError for these inputs.
    assert parse_tier_map(raw) == {}
