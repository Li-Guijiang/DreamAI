"""A style shifts the temperature but never outside the band the site sends."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.main import (  # noqa: E402
    MAX_TEMPERATURE,
    MIN_TEMPERATURE,
    STYLE_TEMPERATURE,
    apply_style_temperature,
)


@pytest.mark.parametrize("style", sorted(STYLE_TEMPERATURE))
def test_a_style_moves_the_temperature_the_documented_way(style):
    assert apply_style_temperature(0.7, style) == pytest.approx(
        0.7 + STYLE_TEMPERATURE[style], abs=1e-6
    )


def test_an_unknown_style_changes_nothing():
    assert apply_style_temperature(0.7, "nonsense") == pytest.approx(0.7, abs=1e-6)
    assert apply_style_temperature(0.7, "") == pytest.approx(0.7, abs=1e-6)


@pytest.mark.parametrize(
    ("temperature", "style", "expected"),
    [
        (0.0, "precise", MIN_TEMPERATURE),
        (1.5, "creative", MAX_TEMPERATURE),
        (1.4, "creative", MAX_TEMPERATURE),
    ],
)
def test_the_result_stays_inside_the_band(temperature, style, expected):
    assert apply_style_temperature(temperature, style) == pytest.approx(expected, abs=1e-6)


def test_a_nan_lands_on_the_lower_bound_rather_than_escaping():
    # min(1.5, max(0.0, nan)) is 0.0; the other order would let the NaN through.
    assert apply_style_temperature(float("nan"), "creative") == MIN_TEMPERATURE
