"""The CLI and the web service must classify a question the same way.

The two packages carry separate copies of the intent rules so the web service
can be deployed alone. A keyword added to only one copy silently changed the
answer shape for the same question on one surface.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))

from app import insight as web  # noqa: E402

from dream_ai import insight as local  # noqa: E402

CASES = (
    "报错了",
    "服务启动不了怎么办",
    "接口返回500",
    "设计一下架构",
    "这个怎么做",
    "写一篇周报",
    "翻译这句",
    "什么是 python",
    "你好",
)


def test_intent_rules_agree():
    for text in CASES:
        assert local.classify_intent(text) == web.classify_intent(text), text


def test_intent_prompts_are_identical():
    assert local.INTENT_PROMPTS == web.INTENT_PROMPTS


def test_quality_word_lists_agree():
    from app import quality as web_quality

    from dream_ai import quality as local_quality

    assert local_quality._DEEP_WORDS == web_quality._DEEP_WORDS
    assert local_quality._STRONG_DEEP == web_quality._STRONG_DEEP
    assert local_quality._LIGHT_MAX_CHARS == web_quality._LIGHT_MAX_CHARS
    assert local_quality._DEEP_MIN_CHARS == web_quality._DEEP_MIN_CHARS


def test_quality_tiers_agree():
    from app import quality as web_quality

    from dream_ai import quality as local_quality

    texts = (
        "你好",
        "请详细说明性能与对比方面的取舍",
        "论证与证明的实现方式",
        "```\nprint(1)\n```",
        "为什么架构和原理不同？",
    )
    for text in texts:
        assert local_quality.classify_tier(text) == web_quality.classify_tier(text), text


@pytest.mark.parametrize(
    "text",
    [
        "Hello world. How are you? Fine.",
        "第一句。第一句。",
        "A! A! B? B?",
        "先部署。先部署。再验证。",
    ],
)
def test_sentence_dedupe_agrees_and_keeps_spaces(text):
    from app import quality as web_quality

    from dream_ai import quality as local_quality

    assert local_quality.dedupe_sentences(text) == web_quality.dedupe_sentences(text)


def test_english_sentences_are_not_glued_together():
    from app import quality as web_quality

    from dream_ai import quality as local_quality

    expected = "Hello world. How are you? Fine."
    assert local_quality.dedupe_sentences(expected) == expected
    assert web_quality.dedupe_sentences(expected) == expected


def test_language_and_repeat_rules_agree():
    texts = ("你好 world", "hello world", "", "中文中文")
    for text in texts:
        assert local.detect_language(text) == web.detect_language(text)
    assert local.is_repeat("怎么做", "怎么做") == web.is_repeat("怎么做", "怎么做")


@pytest.mark.parametrize("cap", [0, -5, -1000])
def test_a_non_positive_trim_budget_returns_nothing(cap):
    from app.insight import trim_long_input as web_trim

    from dream_ai.insight import trim_long_input as local_trim

    text = "line one\nline two\nline three"
    assert web_trim(text, cap) == ""
    assert local_trim(text, cap) == ""
