"""A fallback answer must not be stored under the primary model's name."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
WEB = str(Path(__file__).resolve().parent.parent / "web")


@pytest.fixture()
def source():
    return (Path(WEB) / "app" / "main.py").read_text(encoding="utf-8")


def test_the_cache_guard_mentions_the_fallback_flag(source):
    assert "not truncated and not used_fallback" in source


def test_the_fallback_callback_sets_the_flag(source):
    assert "_mark_fallback" in source
    assert "nonlocal used_fallback" in source
    assert "used_fallback = True" in source
    assert "on_fallback=_mark_fallback" in source


def test_the_flag_is_initialised_per_request(source):
    assert "used_fallback = False" in source
    assert source.index("used_fallback = False") < source.index(
        "if cache_key and answered and not truncated and not used_fallback"
    )


def test_cost_uses_the_answering_model(source):
    assert "answered_model = model" in source
    assert "answered_model = settings.fallback_model" in source
    assert "estimate_cost(\n                    answered_model," in source


def test_turn_statistics_use_the_answering_model(source):
    assert "_stats.record_turn(\n                    answered_model," in source
    assert '"model": answered_model,' in source
