"""Rough cost per million tokens, so a usage number has a unit.

Prices are published per model by each vendor and change without notice; the table
is therefore a small, explicitly dated snapshot, and an unknown model returns None
rather than a fabricated number.

The point is not accounting precision. It is answering "is this model ten times
more expensive than the other one" before a bill arrives.
"""

from __future__ import annotations

import math

#: USD per 1M tokens: (input, output). Snapshot 2026-11, list prices.
PRICES: dict[str, tuple[float, float]] = {
    "glm-4-flash": (0.0, 0.0),
    "glm-4-plus": (0.7, 0.7),
    "deepseek-chat": (0.27, 1.1),
    "deepseek-reasoner": (0.55, 2.19),
    "gpt-4o-mini": (0.15, 0.6),
    "gpt-4o": (2.5, 10.0),
    "claude-3-5-haiku-latest": (0.8, 4.0),
    "claude-3-5-sonnet-latest": (3.0, 15.0),
    "gemini-2.0-flash": (0.1, 0.4),
    "gemini-1.5-pro": (1.25, 5.0),
}

#: USD per 1M *cached* input tokens, same snapshot. A prompt cache is billed at a
#: fraction of the list input price, and the fraction is not the same everywhere:
#: it is a tenth at Anthropic, a quarter at Google, a half at OpenAI and about a
#: quarter at DeepSeek. A single multiplier would be wrong for three of the four.
#: Models absent from this table are billed at the full input price - an unknown
#: discount is assumed to be no discount, which overstates rather than flatters.
CACHE_PRICES: dict[str, float] = {
    "deepseek-chat": 0.07,
    "deepseek-reasoner": 0.14,
    "gpt-4o-mini": 0.075,
    "gpt-4o": 1.25,
    "claude-3-5-haiku-latest": 0.08,
    "claude-3-5-sonnet-latest": 0.3,
    "gemini-2.0-flash": 0.025,
    "gemini-1.5-pro": 0.3125,
}


def _count(value: object) -> int:
    """Non-negative finite token count; NaN/Infinity become zero."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    if not math.isfinite(value):
        return 0
    return max(0, int(value))


def _corrupt_count(value: object) -> bool:
    """A non-finite number is corrupt usage data, not an absent count."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return not math.isfinite(value)


def estimate_cost(
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    *,
    cached: int = 0,
) -> float | None:
    """USD for one turn, or None when the model is not in the table.

    ``cached`` is the part of ``prompt_tokens`` that hit a prompt cache. It is a
    subset, not an addition, so it never makes the prompt larger - only cheaper.
    A count that exceeds the prompt is clamped instead of producing a negative
    line: a provider that reports the two numbers inconsistently should not be
    able to reduce the bill.
    """
    price = PRICES.get(model)
    if price is None:
        return None
    # A non-finite count means the usage report is corrupt. Returning a number
    # computed from the zeroed count would understate the bill without a hint;
    # None is rendered as "unknown" by format_cost.
    if _corrupt_count(prompt_tokens) or _corrupt_count(completion_tokens):
        return None
    if _corrupt_count(cached):
        return None
    input_price, output_price = price
    prompt = _count(prompt_tokens)
    completion = _count(completion_tokens)
    cached = min(_count(cached), prompt)
    cached_price = CACHE_PRICES.get(model, input_price)
    prompt_cost = (prompt - cached) * input_price + cached * cached_price
    return round(prompt_cost / 1_000_000 + completion / 1_000_000 * output_price, 6)


def format_cost(total: float | None) -> str:
    """Human form: fractions of a cent are unreadable at full precision."""
    # A non-number reaches ``math.isfinite`` and raises TypeError; a caller that
    # passed a stray string should see "unknown", not a broken chat bubble.
    if isinstance(total, bool) or not isinstance(total, (int, float)):
        return "unknown"
    if not math.isfinite(total) or total < 0:
        # A broken price must not print "$nan" or "$-1.00" in the chat bubble.
        return "unknown"
    if total == 0:
        return "free"
    if total < 0.01:
        return f"${total:.4f}"
    return f"${total:.2f}"


#: An operator overrides a handful of models. A runaway environment value
#: would otherwise mutate the shared price tables with thousands of entries.
MAX_PRICE_ENTRIES = 256


def _entries(raw: str) -> list[tuple[str, list[str]]]:
    """Split ``model=a,b[,c];model2=…`` into ``(model, fields)`` without judging."""
    entries: list[tuple[str, list[str]]] = []
    for item in (raw if isinstance(raw, str) else "").split(";"):
        if len(entries) >= MAX_PRICE_ENTRIES:
            break
        item = item.strip()
        if not item or "=" not in item:
            continue
        model, numbers = item.split("=", 1)
        model = model.strip()
        if not model:
            continue
        entries.append((model, [part.strip() for part in numbers.split(",")]))
    return entries


def _floats(fields: list[str]) -> list[float] | None:
    """The fields as finite non-negative floats, or None if any of them is not."""
    try:
        values = [float(field) for field in fields]
    except ValueError:
        return None
    # nan and inf parse as floats and would quietly make every estimate nan.
    return values if all(math.isfinite(value) and value >= 0 for value in values) else None


def invalid_price_overrides(raw: str) -> list[str]:
    """Entries the price parsers would silently skip.

    ``parse_price_overrides`` deliberately ignores malformed entries so a typo
    cannot poison the table. An operator still needs to know a correction was
    ignored, otherwise the bill keeps using the stale price with no explanation.
    Only the offending entry (a model name and numbers) is returned, truncated
    so it cannot bloat a log line.
    """
    bad: list[str] = []
    for item in (raw if isinstance(raw, str) else "").split(";"):
        item = item.strip()
        if not item:
            continue
        if "=" not in item:
            bad.append(item[:40])
            continue
        model, numbers = item.split("=", 1)
        fields = [part.strip() for part in numbers.split(",")]
        if not model.strip() or len(fields) < 2:
            bad.append(item[:40])
            continue
        if _floats(fields[:2]) is None or (len(fields) >= 3 and _floats(fields[:3]) is None):
            bad.append(item[:40])
    return bad


def parse_price_overrides(raw: str) -> dict[str, tuple[float, float]]:
    """Parse ``model=input,output[,cached];model2=…`` into a price table.

    A published price list is a dated snapshot. A vendor can change a price or
    add a model without a release, so the operator needs a way to correct one
    entry in an environment variable instead of editing source. Malformed pairs
    are skipped rather than allowed to poison the table.

    The third field is optional and is read by :func:`parse_cache_overrides`;
    it is accepted here so a single variable can carry all three numbers.
    """
    result: dict[str, tuple[float, float]] = {}
    for model, fields in _entries(raw):
        if len(fields) < 2:
            continue
        values = _floats(fields[:2])
        if values is None:
            continue
        result[model] = (values[0], values[1])
    return result


def parse_cache_overrides(raw: str) -> dict[str, float]:
    """The optional third number: USD per 1M cached input tokens.

    Only entries that carry it are returned, so a model can be repriced without
    silently claiming its cache price stayed the same.
    """
    result: dict[str, float] = {}
    for model, fields in _entries(raw):
        if len(fields) < 3:
            continue
        values = _floats(fields[:3])
        if values is None:
            continue
        result[model] = values[2]
    return result


def _finite_number(value: object) -> bool:
    """One price: a non-negative finite number, never a bool."""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    )


def check_price_tables() -> list[str]:
    """Named inconsistencies in the two module tables.

    An operator override can introduce a price the parsers accept but the cost
    model cannot sensibly use: a nan, a cached price higher than the list input
    price, or a cached price for a model with no base price at all. Finding that
    at startup is cheaper than explaining a bill that went down as usage rose.
    """
    issues: list[str] = []
    for model, pair in PRICES.items():
        if (
            not isinstance(pair, tuple)
            or len(pair) != 2
            or not all(_finite_number(value) for value in pair)
        ):
            issues.append(f"{model}: invalid price pair")
    for model, cached in CACHE_PRICES.items():
        if not _finite_number(cached):
            issues.append(f"{model}: invalid cached price")
            continue
        pair = PRICES.get(model)
        if pair is None:
            issues.append(f"{model}: cached price without a base price")
            continue
        if (
            isinstance(pair, tuple)
            and len(pair) == 2
            and _finite_number(pair[0])
            and cached > pair[0]
        ):
            issues.append(f"{model}: cached price exceeds input price")
    return issues


def configure_prices(raw: str) -> dict[str, tuple[float, float]]:
    """Apply operator overrides to the module tables and return what was applied."""
    overrides = parse_price_overrides(raw)
    PRICES.update(overrides)
    CACHE_PRICES.update(parse_cache_overrides(raw))
    return overrides
