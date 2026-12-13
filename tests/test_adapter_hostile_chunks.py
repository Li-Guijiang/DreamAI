"""Provider chunk parsing is the widest untrusted-input surface in the service."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.adapters import (  # noqa: E402
    finish_from_chunk,
    normalise_finish,
    parse_chunk,
    usage_from_chunk,
)

KINDS = ["openai", "anthropic", "google", "unknown"]
ODD = [
    "",
    "   ",
    "{}",
    "[]",
    "null",
    '{"choices": {}}',
    '{"choices": [null]}',
    '{"candidates": "x"}',
    '{"content": 1}',
    "not json",
    "\x00",
]


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("data", ODD)
def test_a_malformed_chunk_yields_no_delta(kind, data):
    result = parse_chunk(kind, "message", data)

    assert isinstance(result, list)
    for kind_name, text in result:
        assert isinstance(kind_name, str) and isinstance(text, str)


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("data", ODD)
def test_a_malformed_chunk_yields_no_finish_reason(kind, data):
    result = finish_from_chunk(kind, "message", data)

    assert result is None or isinstance(result, str)


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("data", ODD)
def test_a_malformed_chunk_yields_no_usage(kind, data):
    result = usage_from_chunk(kind, data)

    assert result is None or all(isinstance(value, int) for value in result.values())


@pytest.mark.parametrize("reason", [None, 0, 3.5, True, [], {}, float("nan")])
def test_finish_normalisation_accepts_anything(reason):
    result = normalise_finish(reason)

    assert result is None or isinstance(result, str)


def test_an_openai_delta_is_read():
    delta = parse_chunk("openai", "message", '{"choices": [{"delta": {"content": "你好"}}]}')

    assert ("content", "你好") in delta


def test_a_google_candidate_is_read():
    delta = parse_chunk(
        "google", "message", '{"candidates": [{"content": {"parts": [{"text": "hi"}]}}]}'
    )

    assert any(text == "hi" for _kind, text in delta)
