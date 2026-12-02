"""A reserved keyword in tool arguments must not crash the REPL."""

from __future__ import annotations

import pytest

from dream_ai.core.agent import DreamAIAgent
from dream_ai.exceptions import ToolConfirmationRequired


class Tool:
    def __init__(self, requires_confirmation: bool = False) -> None:
        self.requires_confirmation = requires_confirmation


class Tools:
    def __init__(self, tool: Tool) -> None:
        self.tool = tool
        self.calls: list[tuple[str, dict]] = []

    def get(self, name: str) -> Tool:
        return self.tool

    def execute(self, name: str, **kwargs):
        self.calls.append((name, kwargs))
        return "done"


def agent_with(tool: Tool) -> tuple[DreamAIAgent, Tools]:
    agent = object.__new__(DreamAIAgent)
    tools = Tools(tool)
    agent.tools = tools  # type: ignore[attr-defined]
    return agent, tools


def test_safe_arguments_drops_confirmed():
    result = DreamAIAgent.safe_tool_arguments({"expression": "2+3", "confirmed": True})

    assert result == {"expression": "2+3"}


def test_safe_arguments_accepts_none_and_empty():
    assert DreamAIAgent.safe_tool_arguments(None) == {}
    assert DreamAIAgent.safe_tool_arguments({}) == {}


def test_safe_arguments_does_not_mutate_the_input():
    original = {"expression": "2+3", "confirmed": True}

    DreamAIAgent.safe_tool_arguments(original)

    assert original == {"expression": "2+3", "confirmed": True}


def test_safe_arguments_keeps_other_keys():
    result = DreamAIAgent.safe_tool_arguments({"a": 1, "confirmed": False, "b": 2})

    assert result == {"a": 1, "b": 2}


def test_safe_arguments_drops_name_as_well():
    result = DreamAIAgent.safe_tool_arguments({"name": "other", "tz": "UTC"})

    assert result == {"tz": "UTC"}


def test_the_cli_tool_command_filters_a_name_key(monkeypatch, capsys):
    from dream_ai import cli

    agent, tools = agent_with(Tool())
    ui = cli.Console()

    cli._run_tool(agent, 'calculator {"name":"other","expression":"2+3"}', ui)

    assert tools.calls == [("calculator", {"expression": "2+3"})]


def test_safe_arguments_does_not_remove_nested_confirmed_keys():
    arguments = {"payload": {"confirmed": True, "path": "x"}}

    result = DreamAIAgent.safe_tool_arguments(arguments)

    assert result == {"payload": {"confirmed": True, "path": "x"}}


def test_execute_tool_accepts_filtered_arguments():
    agent, tools = agent_with(Tool())

    args = DreamAIAgent.safe_tool_arguments({"x": 1, "confirmed": True})
    result = agent.execute_tool("calc", confirmed=False, **args)

    assert result == "done"
    assert tools.calls == [("calc", {"x": 1})]


def test_a_model_supplied_confirmed_cannot_approve_a_state_change():
    agent, _ = agent_with(Tool(requires_confirmation=True))
    args = DreamAIAgent.safe_tool_arguments({"path": "x", "confirmed": True})

    with pytest.raises(ToolConfirmationRequired):
        agent.execute_tool("write", confirmed=False, **args)


def test_an_explicit_confirmation_still_works():
    agent, tools = agent_with(Tool(requires_confirmation=True))

    agent.execute_tool("write", confirmed=True, **DreamAIAgent.safe_tool_arguments({"path": "x"}))

    assert tools.calls == [("write", {"path": "x"})]


def test_run_tool_calls_filters_reserved_keys():
    agent, tools = agent_with(Tool())
    call = '<<TOOL {"name":"calculator","arguments":{"expression":"2+3","confirmed":true}}>>'

    results = agent.run_tool_calls(call, confirmed=False)

    assert len(results) == 1
    assert tools.calls == [("calculator", {"expression": "2+3"})]


def test_the_cli_tool_command_filters_reserved_keys(monkeypatch, capsys):
    from dream_ai import cli

    agent, tools = agent_with(Tool())
    ui = cli.Console()

    cli._run_tool(agent, 'calculator {"expression":"2+3","confirmed":true}', ui)

    assert tools.calls == [("calculator", {"expression": "2+3"})]


def test_the_cli_rejects_oversized_arguments(capsys):
    from dream_ai import cli
    from dream_ai.tools.parser import MAX_TOOL_CALL_CHARS

    agent, tools = agent_with(Tool())
    ui = cli.Console()
    huge = "x" * (MAX_TOOL_CALL_CHARS + 1)

    cli._run_tool(agent, f'calculator {{"x":"{huge}"}}', ui)

    assert tools.calls == []
    assert "character limit" in capsys.readouterr().out


def test_the_cli_still_reports_invalid_json(capsys):
    from dream_ai import cli

    agent, tools = agent_with(Tool())
    ui = cli.Console()

    cli._run_tool(agent, "calculator {bad", ui)

    assert tools.calls == []
