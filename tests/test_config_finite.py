"""A mistyped float setting must fall back, not poison the running service."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.config import _env_float, _env_optional_float, load_settings  # noqa: E402


@pytest.mark.parametrize("bad", ["nan", "NaN", "inf", "-inf", "Infinity"])
def test_env_float_falls_back_for_non_finite_values(monkeypatch, bad: str):
    monkeypatch.setenv("DREAMAI_FINITE_PROBE", bad)

    assert _env_float("DREAMAI_FINITE_PROBE", 0.5) == 0.5


@pytest.mark.parametrize("bad", ["nan", "inf", "-inf"])
def test_env_optional_float_is_unset_for_non_finite_values(monkeypatch, bad: str):
    monkeypatch.setenv("DREAMAI_FINITE_PROBE", bad)

    assert _env_optional_float("DREAMAI_FINITE_PROBE") is None


def test_a_valid_float_is_kept(monkeypatch):
    monkeypatch.setenv("DREAMAI_FINITE_PROBE", "0.7")

    assert _env_float("DREAMAI_FINITE_PROBE", 0.5) == 0.7
    assert _env_optional_float("DREAMAI_FINITE_PROBE") == 0.7


def test_trusted_proxy_entries_are_bounded(monkeypatch):
    from app.config import MAX_TRUSTED_PROXIES, MAX_TRUSTED_PROXY_CHARS

    monkeypatch.setenv(
        "DREAMAI_TRUSTED_PROXIES",
        ",".join(f"10.0.0.{i}" for i in range(MAX_TRUSTED_PROXIES + 10)),
    )
    assert len(load_settings().trusted_proxies) == MAX_TRUSTED_PROXIES

    monkeypatch.setenv("DREAMAI_TRUSTED_PROXIES", "a" * (MAX_TRUSTED_PROXY_CHARS + 1))
    assert load_settings().trusted_proxies == ()


def test_heartbeat_and_top_p_are_finite_after_a_bad_environment(monkeypatch):
    monkeypatch.setenv("DREAMAI_HEARTBEAT_SECONDS", "nan")
    monkeypatch.setenv("DREAMAI_TOP_P", "inf")
    monkeypatch.setenv("DREAMAI_ADMISSION_TIMEOUT", "-inf")

    settings = load_settings()
    import math

    assert math.isfinite(settings.heartbeat_seconds)
    assert settings.top_p is None
    assert math.isfinite(settings.admission_timeout)
