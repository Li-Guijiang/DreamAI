"""Owner cookie and token checks must fail closed on any visitor input."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app import owner_auth  # noqa: E402


@pytest.fixture(autouse=True)
def configured(monkeypatch):
    monkeypatch.setenv(owner_auth.TOKEN_ENV, "owner-token")
    monkeypatch.setenv(owner_auth.SECRET_ENV, "signing-secret")


@pytest.mark.parametrize("value", ["中文令牌", "tokén", "🔑", "a\x00b", "wrong", ""])
def test_non_ascii_or_wrong_tokens_are_refused_without_raising(value):
    assert owner_auth.verify_token(value) is False


def test_a_matching_token_is_accepted_and_whitespace_is_trimmed():
    assert owner_auth.verify_token("owner-token") is True
    assert owner_auth.verify_token("  owner-token  ") is True


def test_verification_is_disabled_without_configuration(monkeypatch):
    monkeypatch.delenv(owner_auth.TOKEN_ENV, raising=False)
    assert owner_auth.configured() is False
    assert owner_auth.verify_token("owner-token") is False


def test_an_issued_cookie_round_trips():
    cookie = owner_auth.issue_cookie(now=1000)
    assert cookie is not None

    assert owner_auth.verify_cookie(cookie, now=1001) is True
    assert owner_auth.verify_cookie(cookie, now=1000 + owner_auth.MAX_AGE) is True
    assert owner_auth.verify_cookie(cookie, now=1001 + owner_auth.MAX_AGE) is False


@pytest.mark.parametrize(
    "value",
    [
        "",
        "no-dot",
        "abc.def",
        "中文.签名",
        ".sig",
        "100.",
        "1000." + "签" * 64,  # same length as a real signature
        "1000." + "🔑" * 64,
    ],
)
def test_malformed_cookies_are_refused(value):
    assert owner_auth.verify_cookie(value, now=1000) is False


def test_a_cookie_signed_for_a_different_secret_is_refused(monkeypatch):
    cookie = owner_auth.issue_cookie(now=1000)
    monkeypatch.setenv(owner_auth.SECRET_ENV, "another-secret")

    assert owner_auth.verify_cookie(cookie, now=1001) is False
