"""Every intent the classifier can return must have a prompt to go with it.

A missing entry is silent: the request still goes out, just without the line
that tells the model what shape of answer is wanted.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.insight import (  # noqa: E402
    INTENT_CHAT,
    INTENT_CODE,
    INTENT_DESIGN,
    INTENT_ERROR,
    INTENT_EXPLAIN,
    INTENT_PROMPTS,
    INTENT_TRANSLATE,
    INTENT_WRITING,
    classify_intent,
    intent_prompt,
)

ALL_INTENTS = (
    INTENT_CHAT,
    INTENT_CODE,
    INTENT_DESIGN,
    INTENT_ERROR,
    INTENT_EXPLAIN,
    INTENT_TRANSLATE,
    INTENT_WRITING,
)


@pytest.mark.parametrize("intent", ALL_INTENTS)
def test_every_intent_has_an_entry(intent):
    assert intent in INTENT_PROMPTS
    assert isinstance(intent_prompt(intent), str)


@pytest.mark.parametrize("intent", [i for i in ALL_INTENTS if i != INTENT_CHAT])
def test_a_specific_intent_carries_a_usable_instruction(intent):
    # Plain chat is the one intent that needs no shape hint; every other one
    # states what the answer should look like.
    assert intent_prompt(intent).strip()


def test_the_known_intents_are_the_ones_the_prompts_cover():
    # Adding a constant without a prompt should fail here rather than in a reply.
    assert set(INTENT_PROMPTS) == set(ALL_INTENTS)


@pytest.mark.parametrize("intent", ALL_INTENTS)
def test_the_classifier_only_returns_a_known_intent(intent):
    assert classify_intent("任何文本") in ALL_INTENTS


def test_an_unknown_intent_adds_nothing_to_the_prompt():
    # Unknown means "no special shape", the same as plain chat.
    assert intent_prompt("nonsense") == ""
    assert intent_prompt(INTENT_CHAT) == ""


def test_a_prompt_is_one_line():
    for intent in ALL_INTENTS:
        assert "\n" not in intent_prompt(intent)
