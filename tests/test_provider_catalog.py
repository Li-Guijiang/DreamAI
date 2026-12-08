"""The provider catalogue is the site's public promise about what it can serve."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.adapters import build_request  # noqa: E402
from app.providers import (  # noqa: E402
    BYOK_PROVIDERS,
    PROVIDERS,
    get_provider,
    is_known_model,
    public_catalog,
    resolve_model,
)

MESSAGES = [{"role": "user", "content": "hi"}]


@pytest.mark.parametrize("provider_id", BYOK_PROVIDERS)
def test_every_public_provider_is_complete(provider_id):
    provider = get_provider(provider_id)

    assert provider is not None
    assert provider.label and provider.label.strip()
    assert provider.base_url.startswith("https://")
    assert provider.models, f"{provider_id} lists no models"
    assert provider.key_url.startswith("https://") if provider.key_url else True


def test_every_byok_id_resolves_to_a_real_provider():
    for provider_id in BYOK_PROVIDERS:
        assert provider_id in PROVIDERS


@pytest.mark.parametrize("provider_id", sorted(PROVIDERS))
def test_every_provider_builds_a_streaming_request(provider_id):
    url, headers, payload = build_request(
        PROVIDERS[provider_id],
        api_key="k",
        model="m",
        messages=MESSAGES,
        temperature=0.5,
        max_tokens=256,
    )

    assert url.startswith("https://")
    assert headers
    assert payload


@pytest.mark.parametrize("provider_id", sorted(PROVIDERS))
def test_every_listed_model_is_known(provider_id):
    for entry in PROVIDERS[provider_id].models:
        assert is_known_model(provider_id, entry.id)


def test_a_listed_model_is_returned_unchanged():
    entry = PROVIDERS["deepseek"].models[0]

    assert resolve_model("deepseek", entry.id) == entry.id


def test_a_custom_gateway_id_is_passed_through():
    # A gateway may expose names this site cannot enumerate, so a non-empty
    # custom id is trusted rather than replaced.
    assert resolve_model("deepseek", "my-private-deployment") == "my-private-deployment"


@pytest.mark.parametrize("requested", [None, "", "   "])
def test_an_empty_request_falls_back_to_the_provider_default(requested):
    assert resolve_model("deepseek", requested) == PROVIDERS["deepseek"].models[0].id


def test_the_public_catalog_never_exposes_a_key_or_an_internal_url():
    text = repr(public_catalog())

    assert "sk-" not in text
    assert "/api_keys" in text or "keyUrl" in text
    assert "localhost" not in text
