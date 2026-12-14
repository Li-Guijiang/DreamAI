"""Reply post-processing shared by the CLI and the desktop shell.

The web service streams, so it cannot rewrite text after sending it; the local
surfaces generate whole replies and can. These helpers are deliberately tiny and
pure so they stay cheap to call on every turn.
"""

from __future__ import annotations

import math
import re

_FENCE = "```"


def _text(value: object) -> str:
    """The text helpers receive model output and hand-edited snapshots.

    ``value or ""`` still lets a truthy non-string through to ``.strip()``,
    which raised AttributeError from inside a quality check.
    """
    return value if isinstance(value, str) else ""


def close_fences(text: str) -> str:
    """Close a code fence the model left open, so the rest renders as code.

    Count whole fence lines instead of raw substring occurrences: a four
    backtick delimiter contains `` ``` `` twice, so ``text.count("```")``
    reports an even number for a single open fence.
    """
    if not _text(text):
        return _text(text)
    open_fence = ""
    for line in text.splitlines():
        stripped = line.strip()
        marker = ""  # a run of three or more backticks at the start of a line
        match = re.match(r"`{3,}", stripped)
        if match:
            marker = match.group(0)
        if not marker:
            continue
        # Closing with a different-length fence leaves the block open in
        # Markdown, so remember what this particular block started with.
        if not open_fence:
            open_fence = marker
        elif marker[0] == open_fence[0] and len(marker) >= len(open_fence):
            open_fence = ""
    if open_fence:
        return text.rstrip() + "\n" + open_fence
    return text


def dedupe_sentences(text: str) -> str:
    """Drop sentences repeated back to back, a common small-model loop."""
    if not _text(text):
        return _text(text)
    # Split off the whitespace too, so a repeated English sentence does not
    # glue its neighbour to the previous one ("How are you?Fine.").
    parts = re.split(r"(?<=[。！？!?])(\s*)", text)
    kept: list[str] = []
    previous = ""
    index = 0
    while index < len(parts):
        sentence = parts[index]
        separator = parts[index + 1] if index + 1 < len(parts) else ""
        index += 2
        if not sentence or sentence.strip() == previous:
            continue
        kept.append(sentence + separator)
        previous = sentence.strip()
    return "".join(kept).rstrip()


def looks_empty(text: str) -> bool:
    """True when a reply carries no usable content.

    A run of punctuation such as "。。。" passes a bare length check but is no
    more useful than an empty reply. Require at least one letter, digit or
    Han character, plus the known refusal phrases which do carry meaning.
    """
    body = _text(text).strip()
    if len(body) < 2:
        return True
    if body in {"抱歉，我无法回答。", "我无法回答这个问题。"}:
        return False
    return not any(char.isalnum() for char in body)


# --- Reply sizing ---------------------------------------------------------
#
# The web service sizes every turn to its question (see web/app/quality.py). The
# local surfaces never did: a one-line greeting and a design review both asked the
# provider for its maximum. The thresholds below are the same ones, kept here so
# this package can be installed without the web app.

TIER_LIGHT = "light"
TIER_STANDARD = "standard"
TIER_DEEP = "deep"

#: Each of these asks for reasoning rather than recall; one is enough.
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
    return any(word in body and len(stripped) > len(word) for word in _STRONG_DEEP)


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

#: (light, deep) caps, applied on top of whatever the caller configured.
_LIGHT_CAP = 768
_DEEP_ALLOWANCE = 1024
_DEEP_CAP = 8192


def classify_tier(text: str) -> str:
    """Rate a question as light, standard or deep.

    The rating decides how much room the model gets, so it only has to be roughly
    right. Length, pasted code and the vocabulary of trade-off questions are
    enough signal for that.
    """
    body = _text(text).strip()
    if not body:
        return TIER_LIGHT
    if "```" in body or re.search(r"\b(traceback|exception|error|stack trace)\b", body, re.I):
        return TIER_DEEP

    questions = body.count("?") + body.count("？")
    # The strong vocabulary is checked before the short-question shortcut.
    # Otherwise "设计一个分布式系统架构" (11 characters) was rated light and
    # answered under a "one or two sentences" hint.
    if _has_strong_signal(body):
        return TIER_DEEP
    if len(body) <= _LIGHT_MAX_CHARS and questions <= 1:
        return TIER_LIGHT

    deep_hits = sum(1 for word in _DEEP_WORDS if word in body)
    if len(body) >= _DEEP_MIN_CHARS or deep_hits >= 2 or questions >= 3:
        return TIER_DEEP
    return TIER_STANDARD


def reply_budget(tier: str, base: int) -> int:
    """Token budget for a tier, given the caller's configured maximum.

    A non-finite or non-numeric base used to reach ``int()`` and raise
    (``OverflowError`` for infinity, ``ValueError`` for NaN); it now falls back
    to the documented default.
    """
    if isinstance(base, bool) or not isinstance(base, (int, float)) or not math.isfinite(base):
        base = 1024
    base = max(1, int(base)) if base else 1024
    if tier == TIER_LIGHT:
        return min(base, _LIGHT_CAP)
    if tier == TIER_DEEP:
        return min(base + _DEEP_ALLOWANCE, _DEEP_CAP)
    return base


def tier_hint(tier: str) -> str:
    """One line telling the model how much room it has."""
    if tier == TIER_LIGHT:
        return "本轮问题很直接：一两句话答完，不展开背景，不列清单。"
    if tier == TIER_DEEP:
        return "本轮问题需要推演：先给结论，再给依据与取舍；复杂处用分步或表格，避免大段散文。"
    return ""


#: Short fragments built around one of these cannot be answered on their own;
#: the subject lives in an earlier turn.
_PRONOUNS = ("它", "他", "她", "这个", "那个", "上面", "前面", "刚才", "这样", "上述", "此")


def needs_context(text: str) -> bool:
    """True when the message is a follow-up that cannot stand on its own.

    Short messages with a pronoun, or fragments with no punctuation and no verb,
    are the two shapes that fail without the previous turn; both are cheap to
    detect. Mirrors ``web/app/quality.py``.
    """
    body = _text(text).strip()
    if not body:
        return False
    if len(body) <= 20 and any(word in body for word in _PRONOUNS):
        return True
    return len(body) <= 6 and not re.search(r"[，。！？,.!?]", body)


def build_digest(messages: list[dict[str, str]], max_chars: int = 600) -> str:
    """Fold earlier turns into a short labelled digest, newest last.

    Only role, order and a clipped opening of each message survive, which is what
    a follow-up needs in order to know what "it" refers to. Mirrors
    ``web/app/quality.py``.
    """
    lines: list[str] = []
    budget = max_chars if isinstance(max_chars, (int, float)) and math.isfinite(max_chars) else 0
    # A broken container or a damaged entry must not abort the reply.
    for message in messages if isinstance(messages, (list, tuple)) else ():
        if budget <= 0:
            break
        if not isinstance(message, dict):
            continue
        role = "用户" if message.get("role") == "user" else "助手"
        content = re.sub(r"\s+", " ", _text(message.get("content"))).strip()
        if not content:
            continue
        clip = content[: max(40, min(120, budget // 2))]
        line = f"- {role}：{clip}"
        lines.append(line)
        budget -= len(line)
    return "\n".join(lines)


def compress_history(
    messages: list[dict[str, str]], max_chars: int, keep_turns: int = 6
) -> tuple[list[dict[str, str]], str]:
    """Keep the newest ``keep_turns`` messages, digest the rest.

    Returns the kept messages and a digest of what was folded away. The digest is
    empty when nothing was dropped.
    """
    keep = max(0, int(keep_turns))
    if keep == 0:
        # messages[-0:] is the whole list in Python, not an empty tail.
        return [], build_digest(list(messages), max_chars)
    if len(messages) <= keep:
        return list(messages), ""

    tail = list(messages)[-keep:]
    head = list(messages)[:-keep]
    total = sum(len(m.get("content") or "") for m in tail)
    if total <= max_chars:
        return list(messages), ""
    return tail, build_digest(head)


def dedupe_messages(messages: list[dict[str, str]]) -> list[dict[str, str]]:
    """Drop consecutive messages that repeat the same role and text.

    Pressing enter twice, or replaying a shell history line, sends the same turn
    twice; the model then answers as if it were asked twice, which spends the
    budget for no extra information. Mirrors ``web/app/quality.py``.
    """
    result: list[dict[str, str]] = []
    # A broken container or entry is "no history", not an error.
    for message in messages if isinstance(messages, (list, tuple)) else []:
        if not isinstance(message, dict):
            continue
        if result:
            previous = result[-1]
            if previous.get("role") == message.get("role") and previous.get(
                "content"
            ) == message.get("content"):
                continue
        result.append(message)
    return result
