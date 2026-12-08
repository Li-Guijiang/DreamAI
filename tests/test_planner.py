"""The offline planner must resolve a concrete request or fall back, never crash."""

from __future__ import annotations

import pytest

from dream_ai.autonomy.planner import RuleBasedPlanner


@pytest.mark.parametrize("objective", [None, "", "   ", "算了"])
def test_an_empty_objective_falls_back_to_conversation(objective) -> None:
    steps = RuleBasedPlanner().decompose(objective)

    assert len(steps) == 1
    assert steps[0].tool is None


def test_a_chinese_calculate_phrase_produces_a_calculator_step() -> None:
    # "算一下" is the natural phrasing; without the keyword the planner used to
    # fall through to a conversation step and never call the calculator.
    steps = RuleBasedPlanner().decompose("算一下 2+3")

    assert [step.tool for step in steps] == ["calculator"]
    assert steps[0].arguments == {"expression": "2+3"}


def test_a_time_question_produces_a_clock_step() -> None:
    steps = RuleBasedPlanner().decompose("现在几点了")

    assert [step.tool for step in steps] == ["clock"]


def test_an_arithmetic_word_without_numbers_stays_conversational() -> None:
    steps = RuleBasedPlanner().decompose("帮我算算该怎么办")

    assert steps[0].tool is None
