"""What a visitor sees when a request fails.

The contract has two halves: the frame must be machine-readable (code and
retryable), and the sentence must never echo an upstream payload or a key.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.errors import (  # noqa: E402
    GENERIC,
    error_code,
    error_payload,
    final_message,
    is_retryable,
    usable_detail,
    user_message,
)


def test_an_empty_message_gets_the_generic_sentence():
    # A blank bubble is the worst possible failure state: nothing to read and
    # nothing to report.
    assert error_payload("   ")["message"] == GENERIC
    assert error_payload(None)["message"] == GENERIC


@pytest.mark.parametrize("status", [400, 401, 403, 404, 408, 413, 422, 429, 500, 502, 503, 504])
def test_every_failure_carries_a_code_and_a_retry_flag(status):
    payload = error_payload("boom", status=status)

    assert payload["code"]
    assert isinstance(payload["retryable"], bool)
    assert payload["status"] == status


def test_a_status_is_classified_once_and_consistently():
    # The three sets must not overlap, or the same status would be retryable
    # for one caller and terminal for another.
    for status in range(400, 600):
        assert error_code(status) in {"auth", "payload", "rate_limit", "address", "upstream"}
    assert is_retryable(429) and is_retryable(503)
    assert not is_retryable(401) and not is_retryable(404)


def test_an_upstream_traceback_is_never_shown():
    raw = "Traceback (most recent call last):\n  File x.py, line 1\nKeyError: 'k'"

    assert final_message(400, raw=raw) == user_message(400)
    assert not usable_detail(raw)


def test_a_short_explanation_is_shown_as_written():
    raw = "模型 id 不存在，请检查设置。"

    assert final_message(400, raw=raw) == raw


def test_a_missing_status_uses_the_transport_sentence():
    # No status means the request never reached a server.
    assert final_message(None, raw="连接超时，请重试。") == "连接超时，请重试。"
    assert final_message(None, raw="Traceback ...") == GENERIC


def test_a_provider_key_never_reaches_the_sentence():
    sentence = user_message(401, "DeepSeek")

    assert "DeepSeek" in sentence
    assert "sk-" not in sentence
