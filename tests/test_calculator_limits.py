"""A single generated expression must not consume the whole process."""

from __future__ import annotations

import pytest

from dream_ai.exceptions import ToolError
from dream_ai.tools.builtin.calculator import (
    MAX_AST_NODES,
    MAX_EXPONENT,
    MAX_EXPRESSION_CHARS,
    CalculatorTool,
)


@pytest.fixture()
def tool() -> CalculatorTool:
    return CalculatorTool()


def test_a_nested_power_is_rejected(tool):
    with pytest.raises(ToolError, match="Exponent"):
        tool.run("9**9**9")


def test_an_exponent_above_the_cap_is_rejected(tool):
    with pytest.raises(ToolError, match="Exponent"):
        tool.run(f"2**{MAX_EXPONENT + 1}")


def test_an_exponent_at_the_cap_is_allowed(tool):
    result = tool.run(f"1**{MAX_EXPONENT}")

    assert result.endswith("= 1")


def test_an_oversized_expression_is_rejected(tool):
    with pytest.raises(ToolError, match="characters"):
        tool.run("1+" * (MAX_EXPRESSION_CHARS + 1))


def test_an_expression_with_too_many_terms_is_rejected(tool):
    with pytest.raises(ToolError, match="too many terms"):
        tool.run("+".join(["1"] * (MAX_AST_NODES + 10)))


def test_a_very_small_result_is_still_allowed(tool):
    assert tool.run("2**100").endswith("= " + str(2**100))


def test_ordinary_arithmetic_is_unaffected(tool):
    assert tool.run("2+3*4").endswith("= 14")
    assert tool.run("sqrt(144)").endswith("= 12")


def test_an_empty_expression_is_rejected(tool):
    with pytest.raises(ToolError, match="non-empty"):
        tool.run("  ")
