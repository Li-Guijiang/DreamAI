"""Forwarded headers only count when the peer is a configured proxy."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.peer import forwarded_ip, forwarded_proto, normalise_address, peer_is_trusted  # noqa: E402

TRUSTED = ("10.0.0.0/8",)


@pytest.mark.parametrize("peer", ["1.2.3.4", "unknown", "", "8.156.85.180"])
def test_an_untrusted_peer_cannot_set_the_client_address(peer):
    headers = {"x-forwarded-for": "9.9.9.9", "x-real-ip": "8.8.8.8"}

    assert forwarded_ip(peer, headers, TRUSTED) is None
    assert forwarded_proto(peer, {"x-forwarded-proto": "https"}, TRUSTED) is None


def test_a_trusted_proxy_can_forward_a_real_address():
    assert forwarded_ip("10.1.2.3", {"x-real-ip": "203.0.113.7"}, TRUSTED) == "203.0.113.7"
    assert (
        forwarded_ip("10.1.2.3", {"x-forwarded-for": "203.0.113.8, 10.0.0.1"}, TRUSTED)
        == "203.0.113.8"
    )


@pytest.mark.parametrize("value", ["unknown", "localhost", "x", "", "1.2.3.4:5678"])
def test_nonsense_forwarded_values_are_ignored(value):
    assert forwarded_ip("10.1.2.3", {"x-real-ip": value}, TRUSTED) is None


@pytest.mark.parametrize("proto", ["HTTPS", " https ", "http", "ftp", "javascript", ""])
def test_forwarded_scheme_is_restricted_to_two_values(proto):
    result = forwarded_proto("10.1.2.3", {"x-forwarded-proto": proto}, TRUSTED)

    assert result is None or result in {"http", "https"}


def test_a_proxy_address_must_be_a_real_network():
    assert peer_is_trusted("10.2.3.4", TRUSTED) is True
    assert peer_is_trusted("10.2.3.4", ()) is False
    assert peer_is_trusted("not-an-ip", ("not-an-ip",)) is False


def test_address_normalisation_collapses_equivalent_ip_forms():
    assert normalise_address("::ffff:1.2.3.4") == "1.2.3.4"
    assert normalise_address("2001:DB8::1") == "2001:db8::1"
    # A value carrying a port is not an IP literal; the caller must strip it.
    assert normalise_address("[2001:db8::1]:443") == "[2001:db8::1]:443"
