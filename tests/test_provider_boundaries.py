"""Provider ids arrive from configuration and request payloads: validate them."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.providers import (  # noqa: E402
    get_provider,
    is_known_model,
    provider_ids,
    resolve_model,
)

ODD = [None, 0, -1, 3.5, float("nan"), float("inf"), True, [], {}, "  ", "unknown", "x"]


@pytest.mark.parametrize("value", ODD)
def test_an_unusable_provider_id_is_just_unknown(value):
    assert get_provider(value) is None
    assert is_known_model(value, "model") is False


def test_a_known_provider_is_found_case_insensitively():
    first = provider_ids()[0]

    assert get_provider(first) is not None
    assert get_provider(f"  {first.upper()}  ") is not None


@pytest.mark.parametrize("value", ODD)
def test_an_unusable_model_request_returns_a_string(value):
    result = resolve_model("unknown", value)

    assert isinstance(result, str)


def test_an_unknown_provider_passes_a_custom_model_through():
    assert resolve_model("gateway", "custom-model") == "custom-model"


def test_a_known_provider_falls_back_to_its_first_model():
    provider_id = provider_ids()[0]
    provider = get_provider(provider_id)

    assert resolve_model(provider_id, "") == provider.models[0].id
