"""Parse structured tool-call blocks out of plain model text.

A model (or a future provider that emits native ``tool_calls``) may embed one
or more blocks in its reply::

    <<TOOL {"name": "calculator", "arguments": {"expression": "12 * (3 + 4)"}}>>

The parser only extracts the call; it does not run the tool. The agent checks
the name against its registry before executing anything. This convention works
offline and with any OpenAI-compatible model.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from ..exceptions import ToolError

_BLOCK_PATTERN = re.compile(r"<<TOOL\s*(\{.*?\})\s*>>", re.DOTALL)

#: One tool call is a short JSON object, not an arbitrary document. Bounding
#: the payload keeps a malformed model reply from being parsed into a huge
#: object graph before the agent can reject it.
MAX_TOOL_CALL_CHARS = 64 * 1024
# One reply that asks for dozens of tool runs is a runaway model, not a plan.
# Each call costs a subprocess or a file operation, so the count is bounded
# before any of them execute.
MAX_TOOL_CALLS = 8
# A model can emit arbitrary text inside a malformed block. It is quoted back
# in the error message, so keep it on one line and short enough to read.
MAX_ERROR_RAW_CHARS = 160


def _bad(message: str, raw: str) -> ToolError:
    """An error that quotes a bounded, single-line fragment of model output."""
    flat = " ".join((raw or "").split())
    return ToolError(f"{message}: {flat[:MAX_ERROR_RAW_CHARS]}")


def _reject_constant(value: str):
    """json.loads hook: NaN and Infinity are not legitimate tool arguments."""
    raise ValueError(f"non-finite JSON constant: {value}")


@dataclass(frozen=True)
class ToolCall:
    """A single parsed tool invocation."""

    name: str
    arguments: dict[str, Any]
    raw: str


def parse_tool_calls(text: str) -> list[ToolCall]:
    """Return every tool-call block found in ``text``; empty list when none."""
    # A provider that returns a non-string payload, or a hand-edited snapshot,
    # reached the regex as an int and raised TypeError from inside re. A text
    # without tool calls is the honest reading of "not text".
    if not isinstance(text, str):
        return []
    calls: list[ToolCall] = []
    for match in _BLOCK_PATTERN.finditer(text):
        raw = match.group(0)
        payload = match.group(1)
        if len(payload) > MAX_TOOL_CALL_CHARS:
            raise ToolError(
                f"Tool call arguments exceed the {MAX_TOOL_CALL_CHARS}-character limit."
            )
        try:
            data = json.loads(payload, parse_constant=_reject_constant)
        except ValueError as exc:
            raise _bad("Invalid tool-call JSON", raw) from exc
        if not isinstance(data, dict):
            raise _bad("Tool call must be a JSON object", raw)

        name = data.get("name")
        arguments = data.get("arguments", {})
        if not isinstance(name, str) or not name.strip():
            raise _bad("Tool call missing a valid name", raw)
        if not isinstance(arguments, dict):
            raise _bad("Tool arguments must be an object", raw)

        calls.append(ToolCall(name=name.strip(), arguments=arguments, raw=raw))
        if len(calls) > MAX_TOOL_CALLS:
            raise ToolError(
                f"A reply may contain at most {MAX_TOOL_CALLS} tool calls; "
                "split the work into smaller steps."
            )
    return calls
