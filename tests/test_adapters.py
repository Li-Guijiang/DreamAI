"""Each wire format is built and parsed without a network or a key."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.adapters import build_request, parse_chunk  # noqa: E402
from app.providers import PROVIDERS  # noqa: E402

MESSAGES = [
    {"role": "system", "content": "你是 Dream AI"},
    {"role": "user", "content": "你好"},
]


def build(provider_id: str, **kwargs):
    return build_request(
        PROVIDERS[provider_id],
        api_key=kwargs.pop("api_key", "k" * 40),
        model=kwargs.pop("model", "test-model"),
        messages=kwargs.pop("messages", MESSAGES),
        temperature=0.4,
        max_tokens=512,
        **kwargs,
    )


def test_openai_compatible_uses_bearer_and_messages():
    url, headers, payload = build("deepseek")

    assert url == "https://api.deepseek.com/v1/chat/completions"
    assert headers["Authorization"] == "Bearer " + "k" * 40
    assert payload["messages"] == MESSAGES
    assert payload["stream"] is True


def test_anthropic_moves_system_out_of_messages():
    url, headers, payload = build("anthropic", prompt_cache=False)

    assert url == "https://api.anthropic.com/v1/messages"
    assert headers["x-api-key"] == "k" * 40
    assert headers["anthropic-version"]
    assert payload["system"] == "你是 Dream AI"
    assert all(m["role"] != "system" for m in payload["messages"])
    assert payload["max_tokens"] == 512, "Anthropic requires max_tokens"


def test_google_uses_contents_and_key_in_query():
    url, headers, payload = build("google")

    assert ":streamGenerateContent" in url
    assert "key=" in url
    assert "systemInstruction" in payload
    assert payload["contents"][0]["parts"][0]["text"] == "你好"
    assert "Authorization" not in headers


def test_openai_chunk_carries_reasoning_and_content():
    data = json.dumps({"choices": [{"delta": {"reasoning_content": "想", "content": "答"}}]})

    assert parse_chunk("openai", "message", data) == [("reasoning", "想"), ("content", "答")]


def test_anthropic_chunk_reads_thinking_delta():
    data = json.dumps({"delta": {"type": "thinking_delta", "thinking": "想"}})

    assert parse_chunk("anthropic", "content_block_delta", data) == [("reasoning", "想")]


def test_anthropic_ignores_other_events():
    assert parse_chunk("anthropic", "message_start", "{}") == []


def test_google_chunk_reads_thought_parts():
    data = json.dumps({"candidates": [{"content": {"parts": [{"text": "想", "thought": True}]}}]})

    assert parse_chunk("google", "message", data) == [("reasoning", "想")]


def test_done_and_garbage_are_ignored():
    assert parse_chunk("openai", "", "[DONE]") == []
    assert parse_chunk("openai", "", "not json") == []


def test_upstream_error_is_raised_for_the_route_to_map():
    data = json.dumps({"error": {"message": "余额不足"}})

    with pytest.raises(ValueError, match="余额不足"):
        parse_chunk("openai", "", data)


def build_with(**extra):
    return build_request(
        PROVIDERS["openai"],
        api_key="k" * 40,
        model="m",
        messages=MESSAGES,
        temperature=0.5,
        max_tokens=256,
        **extra,
    )


def test_sampling_knobs_are_optional():
    _, _, payload = build_with()

    assert "top_p" not in payload
    assert "presence_penalty" not in payload


def test_openai_accepts_both_sampling_knobs():
    _, _, payload = build_with(top_p=0.9, presence_penalty=0.2)

    assert payload["top_p"] == 0.9
    assert payload["presence_penalty"] == 0.2


def test_anthropic_takes_top_p_only():
    url, _, payload = build_request(
        PROVIDERS["anthropic"],
        api_key="k" * 40,
        model="m",
        messages=MESSAGES,
        temperature=0.5,
        max_tokens=256,
        top_p=0.7,
        presence_penalty=0.3,
    )

    assert payload["top_p"] == 0.7
    assert "presence_penalty" not in payload


def test_google_spells_top_p_inside_generation_config():
    _, _, payload = build_request(
        PROVIDERS["google"],
        api_key="k" * 40,
        model="m",
        messages=MESSAGES,
        temperature=0.5,
        max_tokens=256,
        top_p=0.6,
    )

    assert payload["generationConfig"]["topP"] == 0.6


def test_openai_compatible_streams_ask_for_a_usage_chunk():
    _, _, payload = build("deepseek")

    assert payload["stream_options"] == {"include_usage": True}


def test_the_usage_request_can_be_switched_off():
    _, _, payload = build("deepseek", include_usage=False)

    assert "stream_options" not in payload


def test_anthropic_and_google_are_untouched_by_the_switch():
    for provider_id in ("anthropic", "google"):
        _, _, payload = build(provider_id, include_usage=False)
        assert "stream_options" not in payload


def test_anthropic_system_prompt_is_marked_cacheable():
    _, _, payload = build("anthropic")

    block = payload["system"][0]
    assert block["type"] == "text"
    assert block["text"] == "你是 Dream AI"
    assert block["cache_control"] == {"type": "ephemeral"}


def test_the_cache_marker_can_be_switched_off():
    _, _, payload = build("anthropic", prompt_cache=False)

    assert payload["system"] == "你是 Dream AI"


def test_no_system_prompt_means_no_empty_block():
    _, _, payload = build(
        "anthropic", messages=[{"role": "user", "content": "你好"}], prompt_cache=True
    )

    assert "system" not in payload


@pytest.mark.parametrize(
    ("kind", "event", "chunk"),
    [
        ("anthropic", "content_block_delta", {"delta": ["bad"]}),
        ("google", "", {"candidates": ["bad"]}),
        ("google", "", {"candidates": [{"content": ["bad"]}]}),
        ("google", "", {"candidates": [{"content": {"parts": ["bad"]}}]}),
        ("openai", "", {"choices": ["bad"]}),
        ("openai", "", {"choices": [{"delta": ["bad"]}]}),
    ],
)
def test_a_malformed_chunk_is_ignored_instead_of_crashing(kind, event, chunk):
    assert parse_chunk(kind, event, json.dumps(chunk)) == []


def test_a_good_part_survives_bad_siblings_in_a_google_chunk():
    chunk = {
        "candidates": [
            "bad",
            {"content": {"parts": ["bad", {"text": "kept", "thought": True}]}},
        ]
    }

    assert parse_chunk("google", "", json.dumps(chunk)) == [("reasoning", "kept")]


def test_only_anthropic_needs_to_be_asked_for_a_cache():
    for provider_id in ("deepseek", "google"):
        _, _, payload = build(provider_id)
        assert "cache_control" not in json.dumps(payload)


@pytest.mark.parametrize("kind", sorted(PROVIDERS))
def test_a_non_finite_sampling_value_never_reaches_the_body(kind):
    # json.dumps writes a NaN as the bare token NaN, which is invalid JSON; the
    # vendor then rejects the whole request for a reason the log cannot explain.
    url, headers, payload = build_request(
        PROVIDERS[kind],
        api_key="k",
        model="m",
        messages=MESSAGES,
        temperature=float("nan"),
        max_tokens=0,
        top_p=float("inf"),
        presence_penalty=float("-inf"),
    )

    body = json.dumps(payload, ensure_ascii=False, allow_nan=False)  # must not raise
    assert "NaN" not in body and "Infinity" not in body


@pytest.mark.parametrize("kind", sorted(PROVIDERS))
def test_a_zero_budget_falls_back_to_the_default(kind):
    _url, _headers, payload = build_request(
        PROVIDERS[kind],
        api_key="k",
        model="m",
        messages=MESSAGES,
        temperature=0.7,
        max_tokens=0,
    )

    if kind == "google":
        assert payload["generationConfig"]["maxOutputTokens"] == 1024
    else:
        assert payload["max_tokens"] == 1024
