"""What one session has spent.

The web service reports tokens and cost per turn through ``/api/usage``. The CLI
and the desktop shell only ever printed a turn counter, even though a hosted call
already returns its own token counts - the numbers were being thrown away by the
provider layer.

This module keeps the running total and, more importantly, keeps track of what it
could not measure: a provider that reports nothing, and a model with no published
price, both make the total a lower bound, and a session view that quietly shows
"$0.00" for either is worse than one that says so.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from .finish import is_truncated
from .pricing import estimate_cost

# Keep the per-model table bounded, matching the web service's statistics.
MAX_TRACKED_MODELS = 64
OTHER_MODEL = "other"


def _token_count(value: object) -> int:
    """A non-negative finite count; NaN/Infinity are treated as zero.

    Providers may serialise usage with ``NaN`` or ``Infinity`` (Python's
    ``json.loads`` accepts both) and ``int()`` raises on them. A bad count
    must not abort the session's accounting.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    if not math.isfinite(value):
        return 0
    return max(0, int(value))


def _counts(usage: Mapping[str, int] | None) -> dict[str, int] | None:
    """Normalise one turn's counts, or None when the provider said nothing."""
    if not usage:
        return None
    prompt = _token_count(usage.get("prompt_tokens"))
    completion = _token_count(usage.get("completion_tokens"))
    # A cached count is a subset of the prompt; a provider that reports it larger
    # than the prompt is clamped rather than believed.
    cached = min(_token_count(usage.get("cached_tokens")), prompt)
    return {"prompt": prompt, "completion": completion, "cached": cached}


class SessionUsage:
    """Running totals for one process, from import to exit."""

    def __init__(self) -> None:
        self.turns = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.cached_tokens = 0
        self.cost_usd = 0.0
        # Turns the provider answered without reporting counts.
        self.unmeasured = 0
        # Turns whose model is not in the price table.
        self.unpriced = 0
        # Turns stopped by the token budget rather than by the model.
        self.truncated = 0
        self.models: dict[str, int] = {}

    @property
    def known_cost(self) -> bool:
        """Whether the total accounts for every turn, rather than a subset."""
        return self.unmeasured == 0 and self.unpriced == 0

    def _bucket(self, model: str) -> str:
        """Which model name to count under, capped like the web statistics.

        A session that switches models repeatedly must not grow the table
        without bound. One slot is reserved for the overflow bucket.
        """
        name = model or "unknown"
        if name != OTHER_MODEL and name not in self.models:
            named = sum(1 for key in self.models if key != OTHER_MODEL)
            if named >= MAX_TRACKED_MODELS - 1:
                return OTHER_MODEL
        return name

    def record(self, model: str, usage: Mapping[str, int] | None, finish: str = "") -> None:
        """Add one model turn, priced if the model is known.

        ``finish`` is the vendor's raw reason; the shared map decides whether it
        means the answer was cut off. A truncated turn still counts as a turn,
        but a session view that hides it looks more complete than it is.
        """
        self.turns += 1
        bucket = self._bucket(model)
        self.models[bucket] = self.models.get(bucket, 0) + 1
        if is_truncated(finish):
            self.truncated += 1
        counts = _counts(usage)
        if counts is None:
            self.unmeasured += 1
            return
        self.prompt_tokens += counts["prompt"]
        self.completion_tokens += counts["completion"]
        self.cached_tokens += counts["cached"]
        cost = estimate_cost(model, counts["prompt"], counts["completion"], cached=counts["cached"])
        if cost is None:
            self.unpriced += 1
        else:
            self.cost_usd += cost

    def snapshot(self) -> dict:
        """The totals, in the spelling the CLI prints."""
        return {
            "turns": self.turns,
            "promptTokens": self.prompt_tokens,
            "completionTokens": self.completion_tokens,
            "cachedTokens": self.cached_tokens,
            "costUsd": round(self.cost_usd, 6),
            "costKnown": self.known_cost,
            "unmeasured": self.unmeasured,
            "unpriced": self.unpriced,
            "truncated": self.truncated,
            "models": dict(self.models),
        }

    def reset(self) -> None:
        """Start counting again, e.g. after /clear."""
        self.__init__()
