"""Owner-session cookie for the private dossier commands.

There is no account system on the public chat. The owner proves possession of a
high-entropy token once by sending ``【主人验证】<token>``; the server then sets a
signed, HttpOnly, SameSite=Lax cookie. The token and signing secret come from
the server environment and are never committed.

The cookie only unlocks the private dossier. It does not change the model,
identity rules, or public quota. The public chat never receives the dossier.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import time

COOKIE_NAME = "dreamai_owner"
TOKEN_ENV = "DREAMAI_OWNER_TOKEN"
SECRET_ENV = "DREAMAI_OWNER_SECRET"
MAX_AGE = 30 * 24 * 60 * 60


def _token() -> str:
    return os.environ.get(TOKEN_ENV, "").strip()


def _secret() -> str:
    return os.environ.get(SECRET_ENV, "").strip()


def configured() -> bool:
    return bool(_token() and _secret())


def verify_token(value: str) -> bool:
    expected = _token()
    if not expected or not value:
        return False
    # compare_digest on str rejects non-ASCII; a visitor can type anything into
    # the verification command, so encode first and compare bytes instead.
    candidate = value.strip()
    return hmac.compare_digest(expected.encode("utf-8"), candidate.encode("utf-8"))


def issue_cookie(now: int | None = None) -> str | None:
    secret = _secret()
    if not secret:
        return None
    expires = int(now if now is not None else time.time()) + MAX_AGE
    payload = str(expires)
    signature = hmac.new(
        secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return f"{payload}.{signature}"


def verify_cookie(value: str, now: int | None = None) -> bool:
    secret = _secret()
    if not secret or not value or "." not in value:
        return False
    raw_expires, signature = value.rsplit(".", 1)
    try:
        expires = int(raw_expires)
    except ValueError:
        return False
    # A signed cookie with a non-positive expiry is never legitimate. The
    # signature already protects this field, but a boundary that is explicitly
    # refused is easier to reason about than one that merely fails `< now`.
    if expires <= 0:
        return False
    if expires < (now if now is not None else time.time()):
        return False
    payload = str(expires)
    expected = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    # The signature comes from the request and may be non-ASCII; compare bytes
    # so a crafted cookie cannot raise out of the auth check.
    return hmac.compare_digest(expected.encode("ascii"), signature.encode("utf-8"))


def is_owner(request) -> bool:
    """True when a request carries a valid signed owner cookie."""
    value = request.cookies.get(COOKIE_NAME, "")
    return verify_cookie(value)


def cookie_header(request, trusted_proxies: tuple[str, ...] = ()) -> str | None:
    value = issue_cookie()
    if not value:
        return None
    # A caller can forge X-Forwarded-Proto to strip the Secure flag from the
    # owner cookie. Only honour it when the peer is a configured proxy.
    from .peer import forwarded_proto

    direct = request.client.host if request.client else ""
    headers = {key.lower(): item for key, item in request.headers.items()}
    proto = forwarded_proto(direct, headers, trusted_proxies) or request.url.scheme
    secure = proto == "https"
    parts = [
        f"{COOKIE_NAME}={value}",
        "Path=/",
        f"Max-Age={MAX_AGE}",
        "HttpOnly",
        "SameSite=Lax",
    ]
    if secure:
        parts.append("Secure")
    return "; ".join(parts)
