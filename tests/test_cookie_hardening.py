"""The owner cookie is only as secure as the trust decision behind it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.owner_auth import (  # noqa: E402
    COOKIE_NAME,
    MAX_AGE,
    SECRET_ENV,
    TOKEN_ENV,
    cookie_header,
    issue_cookie,
    verify_cookie,
)


@pytest.fixture(autouse=True)
def configured_owner(monkeypatch):
    monkeypatch.setenv(SECRET_ENV, "test-secret")
    monkeypatch.setenv(TOKEN_ENV, "test-token")


class Request:
    def __init__(self, host: str, scheme: str, headers: dict | None = None) -> None:
        self.client = type("Client", (), {"host": host})()
        self.url = type("URL", (), {"scheme": scheme})()
        self.headers = headers or {}
        self.cookies: dict[str, str] = {}


def flags(header: str) -> set[str]:
    return {part.strip() for part in header.split(";")[1:]}


def test_a_direct_https_request_gets_a_hardened_cookie():
    header = cookie_header(Request("1.2.3.4", "https"))

    assert header and header.startswith(f"{COOKIE_NAME}=")
    expected = {"Path=/", f"Max-Age={MAX_AGE}", "HttpOnly", "SameSite=Lax", "Secure"}
    assert expected <= flags(header)


def test_a_direct_http_request_has_no_secure_flag():
    header = cookie_header(Request("1.2.3.4", "http"))

    assert "HttpOnly" in flags(header) and "SameSite=Lax" in flags(header)
    assert "Secure" not in flags(header)


def test_a_forged_forwarded_proto_cannot_add_secure_on_plain_http():
    request = Request("1.2.3.4", "http", {"x-forwarded-proto": "https"})

    assert "Secure" not in flags(cookie_header(request))


def test_a_trusted_proxy_may_supply_https():
    request = Request("10.0.0.1", "http", {"x-forwarded-proto": "https"})

    header = cookie_header(request, trusted_proxies=("10.0.0.0/8",))

    assert "Secure" in flags(header)


def test_a_signature_expires_and_rejects_tampering():
    token = issue_cookie(now=1000)

    assert token and verify_cookie(token, now=1000)
    assert not verify_cookie(token, now=1000 + MAX_AGE + 1)
    payload, signature = token.split(".", 1)
    assert not verify_cookie(f"{payload}.{signature[:-1]}0", now=1000)
