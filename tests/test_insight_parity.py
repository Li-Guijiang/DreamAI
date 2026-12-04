"""The CLI and the web service must classify a question the same way.

The two packages carry separate copies of the intent rules so the web service
can be deployed alone. A keyword added to only one copy silently changed the
answer shape for the same question on one surface.
"""

from __future__ import annotations

import sys
from pathlib import Path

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


def test_language_and_repeat_rules_agree():
    texts = ("你好 world", "hello world", "", "中文中文")
    for text in texts:
        assert local.detect_language(text) == web.detect_language(text)
    assert local.is_repeat("怎么做", "怎么做") == web.is_repeat("怎么做", "怎么做")
