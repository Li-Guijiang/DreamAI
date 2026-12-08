"""Pulling an arithmetic expression out of a sentence.

The planner must not emit a calculator step with a missing argument, so this
function is the only thing standing between "算一下" and a tool call that would
fail. It has to say no more often than yes.
"""

from __future__ import annotations

import pytest

from dream_ai.autonomy.planner import RuleBasedPlanner


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('计算 "12 * 12"', "12 * 12"),
        ("算一下 2+3", "2+3"),
        ("what is 2 * 3 + 4", "2 * 3 + 4"),
        ("求 (1+2)*3 的值", "(1+2)*3"),
        ("sqrt(16)", "sqrt(16)"),
    ],
)
def test_a_concrete_expression_is_extracted(text, expected):
    assert RuleBasedPlanner._extract_expression(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "帮我算算该怎么办",
        "算了",
        "计算一下总额",
        "写一个加法函数",
        "",
    ],
)
def test_a_sentence_without_numbers_yields_nothing(text):
    # Returning a bare word here would make the calculator step fail at runtime.
    assert RuleBasedPlanner._extract_expression(text) is None


def test_a_quoted_expression_wins_over_a_stray_digit():
    assert RuleBasedPlanner._extract_expression('第 3 题："7*8" 等于多少') == "7*8"
