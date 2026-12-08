"""Wire formats for the three provider families.

Everything here is a pure function of its arguments: build a request, or turn one
SSE chunk into ``(kind, text)``. No network, no settings - which is what makes the
formats testable without a key.
"""

from __future__ import annotations

import json
import math
from urllib.parse import quote

from .providers import Provider

ANTHROPIC_VERSION = "2023-06-01"


def _usable_number(value: object) -> bool:
    """A finite number a provider can serialise, and not a bool."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value)


def _sampling(value: float | None) -> float | None:
    """A sampling knob that is safe to send, or None to leave it out."""
    if value is None:
        return None
    if not _usable_number(value):
        return None
    return round(float(value), 4)


def build_request(
    provider: Provider,
    *,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    temperature: float,
    max_tokens: int,
    top_p: float | None = None,
    presence_penalty: float | None = None,
    include_usage: bool = True,
    prompt_cache: bool = True,
) -> tuple[str, dict[str, str], dict]:
    """Return ``(url, headers, payload)`` for a streaming request.

    Sampling knobs are optional and provider-specific: OpenAI-compatible endpoints
    take both, Anthropic takes ``top_p`` only, Gemini spells it ``topP`` inside
    ``generationConfig``.

    ``prompt_cache`` marks the system prompt as cacheable on Anthropic, which is
    the one vendor that has to be asked. OpenAI caches long prefixes on its own,
    and Gemini needs a separately created cache, so the flag is a no-op for both.
    """
    # Sampling values are sanitised once, here, for every provider. A NaN or
    # infinite value used to reach the payload verbatim: ``json.dumps`` writes it
    # as the bare token NaN, which is invalid JSON, and the vendor rejects the
    # whole request with a 400 that says nothing about the real cause.
    temperature = _sampling(temperature)
    top_p = _sampling(top_p)
    presence_penalty = _sampling(presence_penalty)
    # A zero or negative budget is not something any vendor accepts; fall back
    # to the documented default rather than sending a value that fails.
    max_tokens = int(max_tokens) if _usable_number(max_tokens) and max_tokens > 0 else 1024
    if provider.kind == "anthropic":
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        chat = [m for m in messages if m["role"] != "system"]
        payload = {
            "model": model,
            "messages": chat,
            "max_tokens": max_tokens,
            "stream": True,
        }
        if temperature is not None:
            payload["temperature"] = temperature
        if system and prompt_cache:
            # The persona and the owner dossier are the same on every turn, which
            # is exactly the prefix a prompt cache is for. One breakpoint is
            # enough; the vendor allows four.
            payload["system"] = [
                {"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}
            ]
        elif system:
            payload["system"] = system
        if top_p is not None:
            payload["top_p"] = top_p
        headers = {
            "x-api-key": api_key,
            "anthropic-version": ANTHROPIC_VERSION,
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        }
        return f"{provider.base_url.rstrip('/')}/v1/messages", headers, payload

    if provider.kind == "google":
        contents = [
            {
                "role": "model" if m["role"] == "assistant" else "user",
                "parts": [{"text": m["content"]}],
            }
            for m in messages
            if m["role"] != "system"
        ]
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        payload: dict = {
            "contents": contents,
            "generationConfig": {"maxOutputTokens": max_tokens},
        }
        if temperature is not None:
            payload["generationConfig"]["temperature"] = temperature
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        if top_p is not None:
            payload["generationConfig"]["topP"] = top_p
        url = (
            f"{provider.base_url.rstrip('/')}/models/{quote(model, safe='')}"
            f":streamGenerateContent?alt=sse&key={quote(api_key, safe='')}"
        )
        return url, {"Content-Type": "application/json"}, payload

    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "stream": True,
    }
    if temperature is not None:
        payload["temperature"] = temperature
    if include_usage:
        # The final SSE chunk then carries a top-level `usage` object. Without
        # this field most vendors simply never send token counts on a stream.
        payload["stream_options"] = {"include_usage": True}
    if top_p is not None:
        payload["top_p"] = top_p
    if presence_penalty is not None:
        payload["presence_penalty"] = presence_penalty
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
    }
    return f"{provider.base_url.rstrip('/')}/chat/completions", headers, payload


def _as_dict(value: object) -> dict:
    """A mapping from upstream, or an empty one when the shape is wrong."""
    return value if isinstance(value, dict) else {}


def _as_list(value: object) -> list:
    """A sequence from upstream, or an empty one when the shape is wrong."""
    return value if isinstance(value, list) else []


def parse_chunk(kind: str, event: str, data: str) -> list[tuple[str, str]]:
    """Turn one SSE event into zero or more ``(content|reasoning, text)`` items."""
    if not data or data == "[DONE]":
        return []
    try:
        chunk = json.loads(data)
    except ValueError:
        return []
    if not isinstance(chunk, dict):
        return []

    if kind == "anthropic":
        if event != "content_block_delta":
            return []
        delta = _as_dict(chunk.get("delta"))
        if delta.get("type") == "thinking_delta" and delta.get("thinking"):
            return [("reasoning", str(delta["thinking"]))]
        if delta.get("type") == "text_delta" and delta.get("text"):
            return [("content", str(delta["text"]))]
        return []

    if kind == "google":
        items: list[tuple[str, str]] = []
        for candidate in _as_list(chunk.get("candidates")):
            content = _as_dict(_as_dict(candidate).get("content"))
            for part in _as_list(content.get("parts")):
                piece = _as_dict(part)
                text = piece.get("text")
                if text:
                    items.append(("reasoning" if piece.get("thought") else "content", str(text)))
        return items

    error = chunk.get("error")
    if error:
        message = error.get("message") if isinstance(error, dict) else str(error)
        raise ValueError(message or "模型服务返回错误")

    choices = _as_list(chunk.get("choices"))
    if not choices:
        return []
    delta = _as_dict(_as_dict(choices[0]).get("delta"))
    items: list[tuple[str, str]] = []
    if isinstance(delta.get("reasoning_content"), str) and delta["reasoning_content"]:
        items.append(("reasoning", delta["reasoning_content"]))
    if isinstance(delta.get("content"), str) and delta["content"]:
        items.append(("content", delta["content"]))
    return items


def _count(value: object) -> int | None:
    """Token counts are non-negative finite numbers; a bool is not a count.

    ``json.loads`` accepts ``NaN`` and ``Infinity`` by default, and ``int()``
    raises on both. A malformed upstream usage chunk must not take the stream
    down, so reject non-finite values before conversion.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(value):
        return None
    return max(0, int(value))


# --- Why a stream stopped --------------------------------------------------
#
# Without this, a reply cut off at max_tokens looks exactly like a complete one:
# the SSE stream ends cleanly, the browser shows a half sentence, and the cache
# then replays that half sentence forever. The vendors spell the reason in three
# different places; the four words below are all downstream code needs to know.

FINISH_LENGTH = "length"
FINISH_STOP = "stop"
FINISH_FILTER = "filter"
FINISH_OTHER = "other"

_LENGTH_REASONS = frozenset({"length", "LENGTH", "max_tokens", "MAX_TOKENS"})
_STOP_REASONS = frozenset({"stop", "STOP", "end_turn", "endTurn", "stop_sequence"})
_FILTER_REASONS = frozenset(
    {
        "content_filter",
        "refusal",
        "SAFETY",
        "RECITATION",
        "BLOCKLIST",
        "PROHIBITED_CONTENT",
        "SPII",
    }
)
# Gemini uses this for "no reason in this chunk", not for a finished answer.
_UNSPECIFIED_REASONS = frozenset({"", "none", "null", "FINISH_REASON_UNSPECIFIED", "unspecified"})


def normalise_finish(reason: object) -> str | None:
    """One vendor reason, folded into length / stop / filter / other.

    ``None`` means the chunk carried no reason at all - the normal case for all
    but the final chunk. Unknown values become ``other`` rather than being
    discarded: a new vendor reason should be visible, not silent.
    """
    if not isinstance(reason, str):
        return None
    raw = reason.strip()
    if raw in _UNSPECIFIED_REASONS:
        return None
    if raw in _LENGTH_REASONS:
        return FINISH_LENGTH
    if raw in _STOP_REASONS:
        return FINISH_STOP
    if raw in _FILTER_REASONS:
        return FINISH_FILTER
    return FINISH_OTHER


def finish_from_chunk(kind: str, event: str, data: str) -> str | None:
    """Read the finish/stop reason out of one SSE chunk, if it has one.

    * OpenAI-compatible: ``choices[0].finish_reason`` in the last chunk;
    * Anthropic: ``delta.stop_reason`` on the ``message_delta`` event;
    * Gemini: ``candidates[0].finishReason`` in the last chunk.
    """
    if not data or data == "[DONE]":
        return None
    try:
        chunk = json.loads(data)
    except ValueError:
        return None
    if not isinstance(chunk, dict):
        return None

    if kind == "anthropic":
        if event != "message_delta":
            return None
        delta = chunk.get("delta") or {}
        if not isinstance(delta, dict):
            return None
        return normalise_finish(delta.get("stop_reason"))

    if kind == "google":
        # ``_as_list`` matters: a whole-dict or numeric ``candidates`` field
        # made ``candidates[0]`` raise and took the stream down.
        candidates = _as_list(chunk.get("candidates"))
        if not candidates or not isinstance(candidates[0], dict):
            return None
        return normalise_finish(candidates[0].get("finishReason"))

    choices = _as_list(chunk.get("choices"))
    if not choices or not isinstance(choices[0], dict):
        return None
    return normalise_finish(choices[0].get("finish_reason"))


def usage_from_chunk(kind: str, data: str) -> dict[str, int] | None:
    """Normalise whatever token counts a provider put in one SSE chunk.

    Three shapes are in the wild:

    * OpenAI-compatible: a final ``usage`` object in the last chunk;
    * Anthropic: ``message_start.message.usage`` for input, then a cumulative
      ``message_delta.usage`` for output;
    * Gemini: ``usageMetadata`` with camel-cased names, often repeated.

    Only the keys actually present are returned, so a caller can accumulate
    across chunks without mistaking a missing value for a zero.

    Three adjustments are made on the way in, because the vendors disagree about
    what a "token count" covers and comparing them raw is misleading:

    * ``cached_tokens`` is reported whenever a prompt cache was involved, as a
      *subset* of ``prompt_tokens``. It is the part billed at the cheaper rate.
    * Anthropic excludes cache reads and cache writes from ``input_tokens``, so
      both are added back; otherwise a cached turn looks cheaper than a fresh
      one on the token line while costing the same.
    * Gemini reports thinking tokens in ``thoughtsTokenCount``, outside
      ``candidatesTokenCount``, so they are folded into the completion total.
    """
    if not data or data == "[DONE]":
        return None
    try:
        chunk = json.loads(data)
    except ValueError:
        return None
    if not isinstance(chunk, dict):
        return None

    if kind == "anthropic":
        usage = chunk.get("usage") or {}
        if chunk.get("type") == "message_start":
            usage = (chunk.get("message") or {}).get("usage") or {}
        if not isinstance(usage, dict):
            return None
        found: dict[str, int] = {}
        # input_tokens counts only what was neither read from nor written to the
        # cache. Summing the three is the number a reader expects: everything
        # that went in this turn.
        parts = [
            count
            for count in (
                _count(usage.get("input_tokens")),
                _count(usage.get("cache_read_input_tokens")),
                _count(usage.get("cache_creation_input_tokens")),
            )
            if count is not None
        ]
        if parts:
            found["prompt_tokens"] = sum(parts)
        cached = _count(usage.get("cache_read_input_tokens"))
        if cached:
            found["cached_tokens"] = cached
        output = _count(usage.get("output_tokens"))
        if output is not None:
            found["completion_tokens"] = output
        return found or None

    if kind == "google":
        meta = chunk.get("usageMetadata") or {}
        if not isinstance(meta, dict):
            return None
        found = {}
        prompt = _count(meta.get("promptTokenCount"))
        if prompt is not None:
            found["prompt_tokens"] = prompt
        # Already contained in promptTokenCount: reported, not added.
        cached = _count(meta.get("cachedContentTokenCount"))
        if cached:
            found["cached_tokens"] = cached
        completion = _count(meta.get("candidatesTokenCount"))
        thoughts = _count(meta.get("thoughtsTokenCount"))
        if completion is not None or thoughts:
            # Thinking is billed as output and is not in candidatesTokenCount.
            found["completion_tokens"] = (completion or 0) + (thoughts or 0)
        return found or None

    usage = chunk.get("usage") or {}
    if not isinstance(usage, dict):
        return None
    found = {}
    for source, target in (
        ("prompt_tokens", "prompt_tokens"),
        ("completion_tokens", "completion_tokens"),
    ):
        count = _count(usage.get(source))
        if count is not None:
            found[target] = count
    # OpenAI nests the count; DeepSeek puts the same idea at the top level.
    details = usage.get("prompt_tokens_details")
    cached = _count(details.get("cached_tokens")) if isinstance(details, dict) else None
    if cached is None:
        cached = _count(usage.get("prompt_cache_hit_tokens"))
    if cached:
        found["cached_tokens"] = cached
    return found or None
