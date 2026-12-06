"""Forwarded headers are trusted only for real addresses and known schemes."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.peer import forwarded_ip, forwarded_proto  # noqa: E402

PROXIES = ("10.0.0.1",)
PEER = "10.0.0.1"


def test_a_non_address_real_ip_is_ignored():
    assert forwarded_ip(PEER, {"x-real-ip": "unknown"}, PROXIES) is None
    assert forwarded_ip(PEER, {"x-real-ip": "1.2.3.4:5678"}, PROXIES) is None


def test_a_valid_real_ip_is_returned():
    assert forwarded_ip(PEER, {"x-real-ip": " 198.51.100.9 "}, PROXIES) == "198.51.100.9"


def test_an_invalid_real_ip_still_allows_forwarded_for():
    headers = {"x-real-ip": "junk", "x-forwarded-for": "198.51.100.8, 10.0.0.1"}

    assert forwarded_ip(PEER, headers, PROXIES) == "198.51.100.8"


def test_an_untrusted_peer_cannot_forward_anything():
    assert forwarded_ip("203.0.113.7", {"x-real-ip": "198.51.100.9"}, PROXIES) is None
    assert forwarded_proto("203.0.113.7", {"x-forwarded-proto": "https"}, PROXIES) is None


def test_only_http_and_https_are_accepted_as_schemes():
    assert forwarded_proto(PEER, {"x-forwarded-proto": "HTTPS"}, PROXIES) == "https"
    assert forwarded_proto(PEER, {"x-forwarded-proto": "javascript:"}, PROXIES) is None
    assert forwarded_proto(PEER, {"x-forwarded-proto": " https "}, PROXIES) == "https"


def test_two_spellings_of_one_address_share_a_bucket():
    from app.peer import normalise_address

    assert normalise_address("::FFFF:1.2.3.4") == "1.2.3.4"
    assert normalise_address("2001:DB8::1") == normalise_address("2001:db8::1")


def test_a_non_address_is_returned_unchanged():
    from app.peer import normalise_address

    assert normalise_address("unknown") == "unknown"
    assert normalise_address("1.2.3.4:8080") == "1.2.3.4:8080"
