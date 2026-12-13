"""Tool-call parsing must ignore non-text input instead of raising from re."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dream_ai.exceptions import ToolError  # noqa: E402
from dream_ai.tools.parser import MAX_TOOL_CALL_CHARS, parse_tool_calls  # noqa: E402


def test_a_well_formed_block_becomes_a_call():
    calls = parse_tool_calls('<<TOOL {"name": "clock", "arguments": {"timezone": "UTC"}} >>')

    assert len(calls) == 1
    assert calls[0].name == "clock"


def test_text_without_blocks_yields_nothing():
    assert parse_tool_calls("普通回答") == []
    assert parse_tool_calls("") == []


@pytest.mark.parametrize("value", [None, 0, 3.5, True, [], {}, float("nan")])
def test_non_text_input_yields_nothing(value):
    assert parse_tool_calls(value) == []


def test_invalid_json_is_our_error_not_a_traceback():
    with pytest.raises(ToolError):
        parse_tool_calls("<<TOOL {not json} >>")


def test_a_block_without_a_name_is_our_error():
    with pytest.raises(ToolError):
        parse_tool_calls('<<TOOL {"arguments": {}} >>')


def test_arguments_that_are_not_an_object_are_refused():
    with pytest.raises(ToolError):
        parse_tool_calls('<<TOOL {"name": "clock", "arguments": []} >>')


def test_an_oversized_payload_is_refused():
    payload = '{"name": "' + "x" * (MAX_TOOL_CALL_CHARS + 10) + '"}'

    with pytest.raises(ToolError):
        parse_tool_calls(f"<<TOOL {payload} >>")
