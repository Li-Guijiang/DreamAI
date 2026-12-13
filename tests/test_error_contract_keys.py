"""Error payloads are the contract every client reads: keys must not drift."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.errors import (  # noqa: E402
    error_code,
    error_payload,
    final_message,
    is_retryable,
    usable_detail,
    user_message,
)

ODD = [None, "", "   ", 0, -1, 3.5, float("nan"), True, [], {}, "x", "a\nb"]


def test_the_payload_always_carries_the_four_contract_keys():
    payload = error_payload("出错了", status=429, code="rate_limited", retryable=True)

    assert set(payload) == {"message", "status", "code", "retryable"}
    assert payload["message"] == "出错了"
    assert payload["status"] == 429
    assert payload["code"] == "rate_limited"
    assert payload["retryable"] is True


@pytest.mark.parametrize("status", [None, 0, -1, 200, 999, "x", 3.5])
def test_an_impossible_status_still_produces_a_usable_payload(status):
    # The status is passed through for clients that log it; the classification
    # lives in ``code``, which must always be a switchable string.
    payload = error_payload("出错了", status=status)

    assert payload["status"] == status
    assert isinstance(payload["code"], str) and payload["code"]
    assert isinstance(payload["retryable"], bool)


def test_a_retryable_flag_follows_the_status():
    assert is_retryable(429) is True
    assert is_retryable(503) is True
    assert is_retryable(400) is False
    assert is_retryable(None) is False


@pytest.mark.parametrize("value", ODD)
def test_string_helpers_never_raise(value):
    assert isinstance(error_code(value), str)
    assert isinstance(user_message(value), str)
    assert isinstance(final_message(value), str)
    assert isinstance(usable_detail(value), bool)


def test_an_empty_message_gets_a_readable_default():
    assert error_payload("").get("message")
    assert user_message("").strip()
