"""Cheap, deterministic helpers that make a reply smarter before the model runs.

Everything here is a pure function over text or message lists: no settings, no
network, no I/O. That keeps the behaviour testable and lets the route compose the
pieces it needs.

Three ideas drive the module:

* **Match the budget to the question.** A greeting does not need 4096 tokens and
  a architecture question should not run at temperature 0.9. ``classify_tier``
  rates the question and ``tier_params`` turns that into generation settings.
* **Repair broken context.** Truncating history at a byte count silently drops the
  turn a pronoun refers to; ``compress_history`` keeps the newest turns and folds
  the older ones into a short digest instead of deleting them outright.
* **Do not lose the subject of a follow-up.** "那它呢？" cannot be answered from a
  three-word message; ``needs_context`` detects that shape and
  ``build_digest`` supplies the missing subject.
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence

TIER_LIGHT = "light"
TIER_STANDARD = "standard"
TIER_DEEP = "deep"

#: Words that usually mean the answer has to weigh trade-offs rather than recall
#: a fact. Kept short on purpose: a long list starts matching ordinary questions.
_DEEP_WORDS = (
    "为什么",
    "对比",
    "比较",
    "权衡",
    "架构",
    "设计一个",
    "方案",
    "实现",
    "重构",
    "优化",
    "分析",
    "原理",
    "推导",
    "证明",
    "排查",
    "调试",
    "部署",
    "报错",
    "性能",
)

_LIGHT_MAX_CHARS = 12
_DEEP_MIN_CHARS = 80

#: A single one of these is enough on its own: each asks for reasoning, not recall.
_STRONG_DEEP = ("为什么", "对比", "比较", "怎么实现", "如何设计", "架构", "原理")
_TRAILING_PUNCT = " \t\u3002\uff1f?!，,\uff1b;\u2026"


def _has_strong_signal(body: str) -> bool:
    """Whether a strong word appears with a real subject beside it.

    "为什么？" and "架构" alone are not questions about anything: the word is the
    whole text. Requiring something beyond the matched word keeps a bare
    "为什么？" out of the deep tier while "如何设计缓存" stays in it, which a
    fixed character count got wrong in both directions.
    """
    stripped = body.strip().rstrip(_TRAILING_PUNCT)
    for word in _STRONG_DEEP:
        if word in body and len(stripped) > len(word):
            return True
    return False


def classify_tier(text: str) -> str:
    """Rate a question as ``light``, ``standard`` or ``deep``.

    The rating only needs to be roughly right: it decides temperature and token
    budget, not correctness. Length, code, and the vocabulary of trade-off
    questions are enough signal for that.
    """
    body = (text or "").strip()
    if not body:
        return TIER_LIGHT

    # Code or logs almost always need room and precision.
    if "```" in body or re.search(r"\b(traceback|exception|error|stack trace)\b", body, re.I):
        return TIER_DEEP

    questions = body.count("?") + body.count("？")
    # The strong vocabulary is checked before the short-question shortcut.
    # Otherwise "设计一个分布式系统架构" (11 characters) was rated light and
    # answered under a "one or two sentences" hint, which is the opposite of
    # what an architecture question needs.
    if _has_strong_signal(body):
        return TIER_DEEP

    if len(body) <= _LIGHT_MAX_CHARS and questions <= 1:
        return TIER_LIGHT

    deep_hits = sum(1 for word in _DEEP_WORDS if word in body)
    if len(body) >= _DEEP_MIN_CHARS or deep_hits >= 2 or questions >= 3:
        return TIER_DEEP
    return TIER_STANDARD


def tier_params(tier: str, base_temperature: float, base_max_tokens: int) -> tuple[float, int, str]:
    """Return ``(temperature, max_tokens, prompt_hint)`` for a tier.

    The hint is appended to the system prompt: it tells the model how much room it
    has, which matters more than the raw numbers for a small model.

    The two baselines are sanitised here as well as at the settings layer: a
    non-finite temperature used to be returned unchanged by ``max``/``min`` and
    reached the provider as ``nan``.
    """
    base_temperature = (
        min(max(base_temperature, 0.0), 2.0) if math.isfinite(base_temperature) else 0.7
    )
    base_max_tokens = max(0, int(base_max_tokens)) if math.isfinite(base_max_tokens) else 4096
    if tier == TIER_LIGHT:
        return (
            min(base_temperature, 0.4),
            min(base_max_tokens, 768),
            "本轮问题很直接：一两句话答完，不展开背景，不列清单。",
        )
    if tier == TIER_DEEP:
        return (
            max(base_temperature, 0.5),
            min(base_max_tokens + 1024, 8192),
            "本轮问题需要推演：先给结论，再给依据与取舍；复杂处用分步或表格，避免大段散文。",
        )
    return base_temperature, base_max_tokens, ""


_PRONOUNS = ("它", "他", "她", "这个", "那个", "上面", "前面", "刚才", "这样", "上述", "此")


def needs_context(text: str) -> bool:
    """True when the message is a follow-up that cannot stand on its own.

    Short messages with a pronoun, or fragments with no verb, are the two shapes
    that fail without the previous turn; both are cheap to detect.
    """
    body = (text or "").strip()
    if not body:
        return False
    if len(body) <= 20 and any(word in body for word in _PRONOUNS):
        return True
    return len(body) <= 6 and not re.search(r"[，。！？,.!?]", body)


def build_digest(messages: Sequence[dict[str, str]], max_chars: int = 600) -> str:
    """Fold earlier turns into a short labelled digest, newest last.

    Only role, order and a clipped opening of each message survive, which is what
    a follow-up needs in order to know what "it" refers to.
    """
    lines: list[str] = []
    # A hand-edited settings snapshot can carry None; an unbounded or broken
    # budget must mean "no room", not a TypeError on the first comparison.
    budget = max_chars if isinstance(max_chars, (int, float)) and math.isfinite(max_chars) else 0
    # None or a non-list is treated as "nothing to fold", like the text helpers
    # in this module; a missing digest must not break the caller.
    for message in messages or ():
        if budget <= 0:
            break
        # A hand-edited snapshot can hold a non-dict entry. Skipping it keeps a
        # damaged history from aborting the whole reply.
        if not isinstance(message, dict):
            continue
        role = "用户" if message.get("role") == "user" else "助手"
        content = re.sub(r"\s+", " ", message.get("content") or "").strip()
        if not content:
            continue
        clip = content[: max(40, min(120, budget // 2))]
        line = f"- {role}：{clip}"
        lines.append(line)
        budget -= len(line)
    return "\n".join(lines)


def compress_history(
    messages: Sequence[dict[str, str]], max_chars: int, keep_turns: int = 6
) -> tuple[list[dict[str, str]], str]:
    """Keep the newest ``keep_turns`` messages, digest the rest.

    Returns the kept messages and a digest of what was folded away. The digest is
    empty when nothing was dropped.
    """
    keep = max(0, int(keep_turns))
    # The caller passes a character budget from settings, but a hand-edited
    # snapshot can carry None. Comparing an int against None raised before any
    # folding could happen; a broken budget now means "fold aggressively".
    budget = max_chars if isinstance(max_chars, (int, float)) and math.isfinite(max_chars) else 0
    if keep == 0:
        # messages[-0:] is the whole list in Python, not an empty tail. The
        # digest budget is a separate concept; reusing the history budget here
        # used to produce a multi-thousand-character "summary".
        return [], build_digest(list(messages))
    if len(messages) <= keep:
        return list(messages), ""

    tail = list(messages)[-keep:]
    head = list(messages)[:-keep]
    total = sum(len(m.get("content") or "") for m in tail)
    if budget > 0 and total <= budget:
        return list(messages), ""
    return tail, build_digest(head)


_FENCE = "```"


def open_fence_marker(text: str) -> str:
    """The delimiter of an unclosed fence, or an empty string.

    Counting raw ````` `` substrings is wrong for a four-backtick delimiter,
    which contains the three-backtick pattern twice. Only line-leading runs
    are fences, and a closing fence must be at least as long as the opening.
    """
    open_marker = ""
    for line in (text or "").splitlines():
        match = re.match(r"`{3,}", line.strip())
        if not match:
            continue
        marker = match.group(0)
        if not open_marker:
            open_marker = marker
        elif len(marker) >= len(open_marker):
            open_marker = ""
    return open_marker


def close_fences(text: str) -> str:
    """Close a code fence the model left open, so the rest of the answer renders."""
    if not text:
        return text
    marker = open_fence_marker(text)
    return text.rstrip() + "\n" + marker if marker else text


def dedupe_sentences(text: str) -> str:
    """Drop an immediately repeated sentence.

    Small models loop on the same line under long prompts; removing only
    consecutive duplicates never changes meaning.
    """
    if not text:
        return text
    parts = re.split(r"(?<=[。！？!?])(\s*)", text)
    result: list[str] = []
    previous_sentence = ""
    index = 0
    while index < len(parts):
        sentence = parts[index]
        separator = parts[index + 1] if index + 1 < len(parts) else ""
        index += 2
        if not sentence:
            continue
        if sentence.strip() == previous_sentence:
            # Drop the repeated sentence and the whitespace that introduced it.
            continue
        result.append(sentence + separator)
        previous_sentence = sentence.strip()
    # A trailing separator belongs to a sentence we may have just dropped.
    return "".join(result).rstrip()


def looks_empty(text: str) -> bool:
    """True when a reply carries no usable content.

    A run of punctuation such as "。。。" passes a bare length check but is no
    more useful than an empty reply. Require at least one letter, digit or
    Han character, plus the known refusal phrases which do carry meaning.
    """
    body = (text or "").strip()
    if len(body) < 2:
        return True
    if body in {"抱歉，我无法回答。", "我无法回答这个问题。"}:
        return False
    return not any(char.isalnum() for char in body)


def plan_generation(text: str, base_temperature: float, base_max_tokens: int) -> dict:
    """One call that returns everything the route needs for a turn.

    Keeps the two heuristics together so the route has a single entry point and the
    whole decision (tier, temperature, budget, hint) stays testable without a
    provider.
    """
    tier = classify_tier(text)
    temperature, max_tokens, hint = tier_params(tier, base_temperature, base_max_tokens)
    return {
        "tier": tier,
        "temperature": min(1.5, max(0.0, temperature)),
        "max_tokens": max(128, min(8192, max_tokens)),
        "hint": hint,
    }


def respect_cap(max_tokens: int, user_cap: int | None) -> int:
    """Never exceed a token limit the caller asked for explicitly.

    The deep tier raises the budget, which is right by default and wrong when the
    user pinned maxTokens for cost or latency reasons.
    """
    if user_cap is None:
        return max_tokens
    return max(128, min(max_tokens, user_cap))


def dedupe_messages(messages: Sequence[dict[str, str]]) -> list[dict[str, str]]:
    """Drop consecutive messages that repeat the same role and text.

    A client that retries after a dropped connection, or a user who presses send
    twice, sends the same turn twice; the model then answers as if it were asked
    twice, which doubles the budget for no extra information.
    """
    result: list[dict[str, str]] = []
    # A missing list is "no history", not an error; the module's text helpers
    # already accept None the same way.
    for message in messages or []:
        if (
            result
            and result[-1].get("role") == message.get("role")
            and (result[-1].get("content") or "").strip() == (message.get("content") or "").strip()
        ):
            continue
        result.append(dict(message))
    return result


def unclosed_fence(text: str) -> bool:
    """True when an answer opened a code fence it never closed.

    A streamed answer cannot be rewritten after the fact, but the last delta can
    still be appended before the connection closes. Counting fences is enough:
    an inline triple backtick pair inside prose still leaves an even count.
    """
    return bool(open_fence_marker(text))
