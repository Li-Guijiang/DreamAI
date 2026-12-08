"""Command prefixes must not swallow lookalike commands."""

from __future__ import annotations

import pytest

from dream_ai.cli import is_run_command


def test_the_bare_command_matches():
    assert is_run_command("/run") is True


def test_the_command_with_a_task_matches():
    assert is_run_command("/run build a website") is True


def test_a_lookalike_command_does_not_match():
    assert is_run_command("/runner") is False
    assert is_run_command("/running") is False


def test_an_unrelated_command_does_not_match():
    for command in ("/help", "/stats", "/tools", "/quit", "/memory"):
        assert is_run_command(command) is False


def test_plain_text_does_not_match():
    assert is_run_command("run this for me") is False


def test_an_empty_string_does_not_match():
    assert is_run_command("") is False


def test_any_whitespace_separates_the_command_from_its_objective():
    # A tab is a normal paste; "/run\tobjective" used to fall through to chat.
    assert is_run_command("/run\tbuild a site") is True
    assert is_run_command("/run\n") is True


def test_a_lookalike_without_a_separator_is_still_rejected():
    assert is_run_command("/runaway") is False


@pytest.mark.parametrize(
    ("line", "name", "expected"),
    [
        ("/tool", "/tool", True),
        ("/tool calculator {}", "/tool", True),
        ("/toolbox", "/tool", False),
        ("/tools", "/tool", False),
        ("/remember", "/remember", True),
        ("/remember 少用感叹号", "/remember", True),
        # A typo used to record "hi" as a preference instead of being unknown.
        ("/rememberxyz hi", "/remember", False),
    ],
)
def test_a_command_requires_a_word_boundary(line, name, expected):
    from dream_ai.cli import is_command

    assert is_command(line, name) is expected
