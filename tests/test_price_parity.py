"""The two price tables must not drift apart.

``dream_ai`` ships without the web app, so the table exists twice. This test is
the only thing keeping the copies honest: it compares both the tables and the
arithmetic, on models a session is likely to use.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.pricing import CACHE_PRICES as WEB_CACHE_PRICES  # noqa: E402
from app.pricing import PRICES as WEB_PRICES  # noqa: E402
from app.pricing import estimate_cost as web_estimate  # noqa: E402
from app.pricing import format_cost as web_format  # noqa: E402

from dream_ai.pricing import CACHE_PRICES as LOCAL_CACHE_PRICES  # noqa: E402
from dream_ai.pricing import PRICES as LOCAL_PRICES  # noqa: E402
from dream_ai.pricing import estimate_cost as local_estimate  # noqa: E402

CASES = (
    ("glm-4-flash", 10_000, 2_000, 0),
    ("deepseek-chat", 8_000, 1_500, 0),
    ("deepseek-chat", 8_000, 1_500, 6_400),
    ("gpt-4o", 1_200, 300, 1_000),
    ("claude-3-5-sonnet-latest", 4_000, 900, 3_500),
    ("gemini-2.0-flash", 2_000, 400, 1_500),
    ("a-model-nobody-priced", 10, 10, 0),
)


def test_the_list_prices_are_identical():
    assert LOCAL_PRICES == WEB_PRICES


@pytest.mark.parametrize("cost", [None, 0.0, 0.0012, 1.5, float("nan"), float("inf"), -1.0])
def test_cost_formatting_agrees(cost):
    assert local_estimate is not None
    from dream_ai.pricing import format_cost as local_format

    assert local_format(cost) == web_format(cost)


def test_the_cached_prices_are_identical():
    assert LOCAL_CACHE_PRICES == WEB_CACHE_PRICES


@pytest.mark.parametrize(("model", "prompt", "completion", "cached"), CASES)
def test_the_arithmetic_agrees(model, prompt, completion, cached):
    assert local_estimate(model, prompt, completion, cached=cached) == web_estimate(
        model, prompt, completion, cached=cached
    )


@pytest.mark.parametrize(
    ("prompt", "completion"),
    [(-100, 200), (100, -200), (-100, -200), (100, 0), (0, 200)],
)
def test_negative_counts_cannot_reduce_the_bill(prompt, completion):
    model = "gpt-4o"
    result = local_estimate(model, prompt, completion)
    assert result == web_estimate(model, prompt, completion)
    assert result >= 0


def test_the_model_table_limits_are_identical():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))
    from app.stats import DEFAULT_MAX_TRACKED_MODELS as WEB_MODELS
    from app.stats import OTHER_MODEL as WEB_OTHER

    from dream_ai.usage import MAX_TRACKED_MODELS as LOCAL_MODELS
    from dream_ai.usage import OTHER_MODEL as LOCAL_OTHER

    assert LOCAL_MODELS == WEB_MODELS
    assert LOCAL_OTHER == WEB_OTHER


def test_a_negative_completion_is_treated_as_zero():
    model = "gpt-4o"
    assert local_estimate(model, 1000, -500) == local_estimate(model, 1000, 0)
    assert web_estimate(model, 1000, -500) == web_estimate(model, 1000, 0)


def test_a_corrupt_count_is_unknown_on_both_sides():
    # Non-finite counts are corrupt usage data, not an absent count: both
    # surfaces report None (rendered as "unknown") instead of billing zero.
    model = "gpt-4o"
    for value in (float("nan"), float("inf"), float("-inf")):
        for estimate in (local_estimate, web_estimate):
            assert estimate(model, value, 100) is None
            assert estimate(model, 100, value) is None
            assert estimate(model, 100, 10, cached=value) is None


def test_a_bool_is_never_a_token_count():
    model = "gpt-4o"
    for estimate in (local_estimate, web_estimate):
        assert estimate(model, True, 10) == estimate(model, 0, 10)


@pytest.mark.parametrize("value", ["x", True, [1], {}, object()])
def test_a_non_numeric_total_renders_as_unknown(value):
    # math.isfinite on a non-number raises TypeError and broke the bubble.
    from dream_ai.pricing import format_cost as local_format

    for format_cost in (local_format, web_format):
        assert format_cost(value) == "unknown"
