"""Safe arithmetic calculator tool.

The expression is parsed with ``ast`` and evaluated by walking an allowlist of
nodes. It never calls ``eval`` and rejects names, attributes, imports,
subscripts, comparisons, and any other unsupported Python construct.
"""

from __future__ import annotations

import ast
import math
import operator
from typing import Any

from ...exceptions import ToolError
from ..base import Tool

_ALLOWED_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.FloorDiv: operator.floordiv,
}

_ALLOWED_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_ALLOWED_FUNCTIONS = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sqrt": math.sqrt,
}

# Without these guards a single model-generated expression such as 9**9**9
# can consume the whole process before any answer is returned.
MAX_EXPRESSION_CHARS = 500
MAX_AST_NODES = 200
MAX_EXPONENT = 1000
MAX_RESULT = 10**300


class CalculatorTool(Tool):
    """Evaluate a numeric arithmetic expression."""

    @property
    def name(self) -> str:
        return "calculator"

    @property
    def description(self) -> str:
        return (
            "Evaluate a safe arithmetic expression using numbers, + - * / % // **, "
            "parentheses, and the functions abs, round, min, max, sqrt."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "The arithmetic expression to evaluate.",
                }
            },
            "required": ["expression"],
        }

    def run(self, expression: str | None = None, **kwargs: Any) -> str:
        text = (expression or "").strip()
        if not text:
            raise ToolError("calculator requires a non-empty 'expression' argument.")
        if len(text) > MAX_EXPRESSION_CHARS:
            raise ToolError(f"Expression must be at most {MAX_EXPRESSION_CHARS} characters.")

        value = self._evaluate(text)
        return f"{text} = {self._format(value)}"

    def _evaluate(self, expression: str) -> float:
        try:
            tree = ast.parse(expression, mode="eval")
        except SyntaxError as exc:
            raise ToolError(f"Invalid arithmetic expression: {expression!r}") from exc
        if sum(1 for _ in ast.walk(tree)) > MAX_AST_NODES:
            raise ToolError(f"Expression has too many terms (limit {MAX_AST_NODES}).")
        try:
            value = self._visit(tree.body)
        except ToolError:
            raise
        except ZeroDivisionError as exc:
            # The agent's tool boundary reports ToolError; a bare ZeroDivision
            # aborted an autonomous run as an unhandled exception.
            raise ToolError("Division by zero.") from exc
        except (TypeError, ValueError, OverflowError) as exc:
            # A negative base with a fractional exponent yields a complex number,
            # which has no place in an arithmetic answer.
            raise ToolError("The expression has no real numeric result.") from exc
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            # A complex result (`(-1)**0.5`) has no place in an arithmetic
            # answer, and ``round`` on it raises a TypeError of its own.
            raise ToolError("The expression has no real numeric result.")
        if isinstance(value, float) and not math.isfinite(value):
            # 1e400 parses to infinity; "= inf" is not an arithmetic answer.
            raise ToolError("Result is not a finite number.")
        return value  # type: ignore[no-any-return]

    def _visit(self, node: ast.AST) -> float:
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)):
                return node.value
            raise ToolError("Only numeric constants are allowed.")

        if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_BIN_OPS:
            left = self._visit(node.left)
            right = self._visit(node.right)
            if type(node.op) is ast.Pow:
                # 9**9**9 used to hang the process: Python computes the inner
                # exponent first, then tries to build an astronomically large
                # integer. Cap the exponent and the result magnitude.
                if abs(right) > MAX_EXPONENT:
                    raise ToolError(f"Exponent must be at most {MAX_EXPONENT}.")
                result = operator.pow(left, right)
                if isinstance(result, (int, float)) and abs(result) > MAX_RESULT:
                    raise ToolError("Result is too large for the calculator.")
                return result
            return _ALLOWED_BIN_OPS[type(node.op)](left, right)

        if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_UNARY_OPS:
            return _ALLOWED_UNARY_OPS[type(node.op)](self._visit(node.operand))

        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in _ALLOWED_FUNCTIONS
        ):
            if node.keywords:
                raise ToolError("Keyword arguments are not supported by the calculator.")
            args = [self._visit(arg) for arg in node.args]
            return _ALLOWED_FUNCTIONS[node.func.id](*args)

        raise ToolError(f"Unsupported expression element: {type(node).__name__}")

    @staticmethod
    def _format(value: float) -> str:
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(round(value, 10))
