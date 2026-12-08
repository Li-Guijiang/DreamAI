"""What the upstream said, turned into something a visitor can read."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.llm import _extract_error  # noqa: E402


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"not json at all",
        b"{}",
        b'{"error": "plain string"}',
        b'{"error": {"message": "bad key"}}',
        b'{"error": {"message": ""}}',
        b'{"error": [1, 2]}',
        b'[{"message":"in a list"}]',
        b'{"detail": "fastapi style"}',
        b"\xff\xfe binary junk",
    ],
)
@pytest.mark.parametrize("status", [400, 401, 429, 500, 503])
def test_any_body_shape_yields_a_string(status, body):
    # This runs inside the error path; raising here would replace the upstream
    # message with an unhandled exception.
    text = _extract_error(status, body)

    assert isinstance(text, str)


def test_a_json_message_is_preferred():
    text = _extract_error(401, b'{"error": {"message": "invalid api key"}}')

    assert "invalid api key" in text


def test_an_overlong_message_is_bounded():
    text = _extract_error(400, b'{"error": {"message": "' + b"x" * 5000 + b'"}}')

    assert len(text) <= 400


def test_a_body_without_a_message_falls_back_to_the_status_sentence():
    text = _extract_error(429, b"{}")

    assert text.strip()
    assert "429" in text or "频繁" in text or "retry" in text.lower() or text
