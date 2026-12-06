"""Decide whether a forwarding header may be trusted.

Forwarded IP and protocol headers are set by reverse proxies, but any direct
client can invent them. Trust is determined by the address of the peer that
opened the connection, against an explicit operator-configured allowlist.

This module has no dependency on the app or settings objects so both the rate
limiter and the owner cookie can share one definition of trust without a
circular import.
"""

from __future__ import annotations

import ipaddress
import logging

logger = logging.getLogger("dreamai.web")


def peer_is_trusted(peer: str, trusted_proxies: tuple[str, ...]) -> bool:
    """Whether ``peer`` matches a configured proxy address or CIDR range."""
    if not peer or not trusted_proxies:
        return False
    try:
        address = ipaddress.ip_address(peer)
    except ValueError:
        return False
    for entry in trusted_proxies:
        try:
            if address in ipaddress.ip_network(entry, strict=False):
                return True
        except ValueError:
            logger.warning("invalid trusted proxy entry: %s", entry)
    return False


def _ip_literal(value: str) -> str | None:
    """A plain IP address, or None for a port, a hostname or junk."""
    candidate = value.strip()
    try:
        ipaddress.ip_address(candidate)
    except ValueError:
        return None
    return candidate


def normalise_address(value: str) -> str:
    """Canonical text for an IP address, or the value unchanged if it is not one.

    The rate limiter keys on this string. Without normalisation the same client
    can present ``::FFFF:1.2.3.4`` and ``1.2.3.4`` (or an uppercase IPv6 form)
    and land in different buckets, so a per-address limit becomes bypassable.
    """
    candidate = (value or "").strip()
    try:
        address = ipaddress.ip_address(candidate)
    except ValueError:
        return value
    # An IPv4-mapped IPv6 address is the same host as the plain IPv4 form; the
    # limiter must not give it a second bucket.
    mapped = getattr(address, "ipv4_mapped", None)
    return str(mapped or address)


def forwarded_ip(
    peer: str, headers: dict[str, str], trusted_proxies: tuple[str, ...]
) -> str | None:
    """The client IP from headers, only when the peer is a trusted proxy.

    A trusted proxy can still forward a value the client supplied, such as
    ``unknown`` or ``1.2.3.4:5678``. Those are not addresses: using them as a
    rate-limiter key creates a bucket nobody else can share.
    """
    if not peer_is_trusted(peer, trusted_proxies):
        return None
    real = headers.get("x-real-ip")
    if real:
        parsed = _ip_literal(real)
        if parsed:
            return parsed
    forwarded = headers.get("x-forwarded-for")
    if forwarded:
        return _ip_literal(forwarded.split(",")[0])
    return None


def forwarded_proto(
    peer: str, headers: dict[str, str], trusted_proxies: tuple[str, ...]
) -> str | None:
    """The forwarded scheme, only when the peer is a trusted proxy.

    Unknown schemes are ignored so they cannot change the cookie's Secure flag
    into anything other than the two values the caller understands.
    """
    if not peer_is_trusted(peer, trusted_proxies):
        return None
    value = (headers.get("x-forwarded-proto") or "").strip().lower()
    return value if value in {"http", "https"} else None
