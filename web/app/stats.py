"""Counters for the numbers the service reports about itself.

`/api/usage` used to read a dict of bare integers kept in `main.py`, which meant
the endpoint and the chat pipeline both had to agree on a set of string keys and
nothing could be added without touching both. This module owns the counters and
the shape of the snapshot; the endpoint stays a formatting layer.

Everything here is plain synchronous code on purpose. The web service runs one
event loop, each counter update happens between two `await` points, and a lock
would only add a scheduling point where a half-updated number could be read.
"""

from __future__ import annotations

import math
import time

#: A custom model id is accepted as-is, so a caller can invent an unlimited
#: number of them. One reserved bucket keeps the per-model table - and the
#: snapshot file - bounded even when a client cycles through random names.
DEFAULT_MAX_TRACKED_MODELS = 64
OTHER_MODEL = "other"

#: Everything a snapshot carries. ``started_at`` is deliberately absent: uptime
#: belongs to the process that is running now, not to the one that wrote the file.
_NUMBER_FIELDS = (
    "requests",
    "failures",
    "prompt_tokens",
    "completion_tokens",
    "cached_tokens",
    "truncated",
    "cost_usd",
    "_ttft_total",
    "_ttft_count",
    "_ttft_max",
    "_admission_wait_total",
    "_admission_wait_count",
    "_admission_wait_max",
    "admission_timeouts",
    "retries",
    "fallbacks",
    "local_answers",
    "blocked",
    "cancelled",
)
_MAP_FIELDS = (
    "_by_tier",
    "_by_intent",
    "_by_provider",
    "_by_finish",
    "_truncated_by_tier",
    "_retries_by_status",
)


def _count(value: object) -> int:
    """A token count is a non-negative integer; a bad value counts as zero.

    ``int(nan)`` and ``int(inf)`` raise, and a provider proxy is free to emit
    either. The local session accounting already treats both as zero; the
    endpoint must do the same rather than abort a finished turn.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    if not math.isfinite(value):
        return 0
    return max(0, int(value))


def _money(value: object) -> float | None:
    """A cost is a finite, non-negative number of dollars."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(value) or value < 0:
        return None
    return float(value)


def _duration(value: object) -> float | None:
    """A timing sample must be a finite, non-negative number of seconds.

    A NaN or Infinity from a broken timer would poison a running total and make
    the snapshot non-serialisable; a negative clock delta is not a duration.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(value) or value < 0:
        return None
    return float(value)


def _finite(value: object) -> bool:
    """A counter is a non-negative finite number; bool and nan are not."""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    )


# A snapshot is read from disk at startup. Without a ceiling a truncated or
# hand-edited file can declare millions of keys and exhaust the process before
# the first request is served.
MAX_SNAPSHOT_MAP_ITEMS = 4096
MAX_SNAPSHOT_MODELS = 1024


def _valid_map(value: object) -> bool:
    return (
        isinstance(value, dict)
        and len(value) <= MAX_SNAPSHOT_MAP_ITEMS
        and all(isinstance(key, str) and _finite(count) for key, count in value.items())
    )


def _valid_model_map(value: object) -> bool:
    return (
        isinstance(value, dict)
        and len(value) <= MAX_SNAPSHOT_MODELS
        and all(isinstance(model, str) and _valid_map(slot) for model, slot in value.items())
    )


class UsageStats:
    """Totals for this process, optionally restored from a previous one."""

    def __init__(
        self,
        started_at: float | None = None,
        max_tracked_models: int = DEFAULT_MAX_TRACKED_MODELS,
    ) -> None:
        self.started_at = started_at if started_at is not None else time.time()
        self.max_tracked_models = max(2, max_tracked_models)
        self.requests = 0
        self.failures = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        # Part of prompt_tokens that was served from a provider-side prompt cache.
        # Kept apart because it is the only part of the bill that gets cheaper the
        # more the service is used.
        self.cached_tokens = 0
        # A reply that stopped because it hit its token budget, not because the
        # model finished. It is a request, but it is not a finished answer.
        self.truncated = 0
        self.cost_usd = 0.0
        # A price list goes stale; when a model is not in it, the total is a
        # lower bound and `/api/usage` has to say so instead of rounding to 0.
        self.known_cost = True
        self._by_model: dict[str, dict[str, float]] = {}
        # TTFT is the number a visitor feels; total time is the number on the
        # bill. They are not proportional, so both are kept.
        self._ttft_total = 0.0
        self._ttft_count = 0
        # The average hides a single 40-second turn behind a hundred fast ones;
        # the worst case is what a visitor actually screenshots.
        self._ttft_max = 0.0
        # Waiting for a concurrency slot is not upstream latency. Tracking it
        # separately tells a queueing problem from a slow provider.
        self._admission_wait_total = 0.0
        self._admission_wait_count = 0
        self._admission_wait_max = 0.0
        self.admission_timeouts = 0
        # A retry that succeeded still cost an extra request upstream. Counting
        # them explains why provider-side traffic exceeds `requests`.
        self.retries = 0
        self._retries_by_status: dict[str, int] = {}
        self.fallbacks = 0
        # Tier is the only thing that explains a model mix: light turns should
        # far outnumber deep ones, or the router is not earning its keep.
        self._by_tier: dict[str, int] = {}
        # The intent mix explains what the site is actually used for, which the
        # tier mix cannot: both are chat, but one is debugging and one is small
        # talk.
        self._by_intent: dict[str, int] = {}
        # Models are per vendor; when a vendor is down, all of its models fail
        # together. Grouping by provider is what turns that into one number.
        self._by_provider: dict[str, int] = {}
        # Why the model stopped, in the four normalised words. "filter" turning
        # up is a different incident from "length" turning up.
        self._by_finish: dict[str, int] = {}
        # A length finish broken down by tier: if all truncations are deep turns,
        # the deep cap is the thing to change, not the global one.
        self._truncated_by_tier: dict[str, int] = {}
        # Two kinds of turn that never reach a model and would otherwise look
        # like traffic: answered locally, and refused by the breaker.
        self.local_answers = 0
        self.blocked = 0
        # A client that hung up mid-stream: tokens were spent, nothing failed,
        # and nothing was delivered either.
        self.cancelled = 0

    def _target_name(self, model: str) -> str:
        """Which bucket a model name belongs to, without creating anything."""
        name = model or "unknown"
        if name != OTHER_MODEL and name not in self._by_model:
            # One slot is reserved for the overflow bucket. Without it, the
            # bucket itself would push the table one entry past its ceiling.
            named = sum(1 for key in self._by_model if key != OTHER_MODEL)
            if named >= self.max_tracked_models - 1:
                return OTHER_MODEL
        return name

    def _slot(self, model: str) -> dict[str, float]:
        return self._by_model.setdefault(
            self._target_name(model),
            {
                "requests": 0,
                "failures": 0,
                "truncated": 0,
                "promptTokens": 0,
                "completionTokens": 0,
                "cachedTokens": 0,
                "costUsd": 0.0,
            },
        )

    def record_turn(
        self,
        model: str,
        *,
        tier: str = "",
        intent: str = "",
        provider: str = "",
        failed: bool = False,
        ttft: float = 0.0,
        truncated: bool = False,
        finish: str = "",
    ) -> None:
        """Count one finished turn, however it ended."""
        self.requests += 1
        slot = self._slot(model)
        slot["requests"] += 1
        if finish:
            self._by_finish[finish] = self._by_finish.get(finish, 0) + 1
        if truncated:
            self.truncated += 1
            slot["truncated"] += 1
            if tier:
                self._truncated_by_tier[tier] = self._truncated_by_tier.get(tier, 0) + 1
        if tier:
            self._by_tier[tier] = self._by_tier.get(tier, 0) + 1
        if intent:
            self._by_intent[intent] = self._by_intent.get(intent, 0) + 1
        if provider:
            self._by_provider[provider] = self._by_provider.get(provider, 0) + 1
        if failed:
            self.failures += 1
            slot["failures"] += 1
        sample = _duration(ttft)
        if sample is not None and sample > 0:
            self._ttft_total += sample
            self._ttft_count += 1
            self._ttft_max = max(self._ttft_max, sample)

    def record_local(self, tier: str = "") -> None:
        """Count a turn answered without calling a model."""
        self.local_answers += 1
        self.requests += 1
        if tier:
            self._by_tier[tier] = self._by_tier.get(tier, 0) + 1
        self._slot("local")["requests"] += 1
        self._by_provider["local"] = self._by_provider.get("local", 0) + 1

    def record_retry(self, status: int | None) -> None:
        """One upstream attempt repeated before any token was shown."""
        self.retries += 1
        key = str(status) if status is not None else "none"
        self._retries_by_status[key] = self._retries_by_status.get(key, 0) + 1

    def record_fallback(self) -> None:
        """The primary failed before any token and the secondary was used."""
        self.fallbacks += 1

    def record_admission_wait(self, seconds: float) -> None:
        """How long a request waited for a concurrency slot."""
        sample = _duration(seconds)
        if sample is None:
            return
        self._admission_wait_total += sample
        self._admission_wait_count += 1
        self._admission_wait_max = max(self._admission_wait_max, sample)

    def record_admission_timeout(self) -> None:
        """A request that gave up before it ever reached the provider."""
        self.admission_timeouts += 1
        self.record_blocked()

    def record_blocked(self) -> None:
        """Count a turn the breaker refused before any work was done."""
        self.blocked += 1
        self.requests += 1
        self.failures += 1

    def record_cancelled(self, model: str) -> None:
        """Count a turn whose client hung up before the answer finished.

        It is not a failure - the model did nothing wrong - and it is not a
        finished answer either, so it carries its own counter instead of
        flattering either of the other two.
        """
        self.requests += 1
        self.cancelled += 1
        self._slot(model)["requests"] += 1

    def avg_ttft(self) -> float:
        """Seconds to first token, averaged over the turns that produced one.

        A cache hit and an early failure both produce no first token, so they are
        left out; including them as zero would flatter a slow service.
        """
        if not self._ttft_count:
            return 0.0
        return self._ttft_total / self._ttft_count

    def record_usage(
        self,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        cost: float | None = None,
        *,
        cached: int = 0,
    ) -> None:
        """Add the provider's own token counts for one turn.

        ``cached`` is the part of ``prompt_tokens`` the prompt cache served; it is
        counted inside the prompt total, never on top of it.
        """
        prompt_tokens = _count(prompt_tokens)
        completion_tokens = _count(completion_tokens)
        cached = min(_count(cached), prompt_tokens)
        self.prompt_tokens += prompt_tokens
        self.completion_tokens += completion_tokens
        self.cached_tokens += cached
        slot = self._slot(model)
        slot["promptTokens"] += prompt_tokens
        slot["completionTokens"] += completion_tokens
        slot["cachedTokens"] += cached
        amount = _money(cost)
        if amount is None:
            # No price, or a broken price: the total stays finite and is marked
            # incomplete rather than showing an authoritative-looking inf.
            self.known_cost = False
        else:
            self.cost_usd += amount
            slot["costUsd"] += amount

    def export_counters(self) -> dict:
        """Aggregate counters only, ready for ``state_store.save_snapshot``.

        The derived ratios in ``snapshot()`` are not exported: they are computed
        from the counters, and storing both invites a disagreement between them.
        """
        data = {name: getattr(self, name) for name in _NUMBER_FIELDS}
        data["known_cost"] = self.known_cost
        for name in _MAP_FIELDS:
            data[name] = dict(getattr(self, name))
        data["_by_model"] = {model: dict(slot) for model, slot in self._by_model.items()}
        return data

    def import_counters(self, counters: dict | None) -> bool:
        """Restore a previous process's totals; return False and change nothing on doubt.

        Validation is all-or-nothing. A truncated or hand-edited file must not
        leave a half-restored counter set that looks plausible in a dashboard.
        Unknown keys are tolerated (an older writer), missing model fields are
        filled from ``_slot``, and ``started_at`` is never touched.
        """
        if not isinstance(counters, dict):
            return False
        for name in _NUMBER_FIELDS:
            if not _finite(counters.get(name)):
                return False
        if not isinstance(counters.get("known_cost"), bool):
            return False
        for name in _MAP_FIELDS:
            if not _valid_map(counters.get(name)):
                return False
        if not _valid_model_map(counters.get("_by_model")):
            return False

        for name in _NUMBER_FIELDS:
            setattr(self, name, counters[name])
        self.known_cost = counters["known_cost"]
        for name in _MAP_FIELDS:
            setattr(self, name, dict(counters[name]))
        self._by_model = {}
        assigned: set[str] = set()
        for model, row in counters["_by_model"].items():
            target = self._target_name(model)
            slot = self._slot(target)
            # Several imported models may land in the same overflow bucket.
            # The first supplies its values; later ones add to them, otherwise
            # the snapshot would silently lose every model but the last.
            overwrite = target not in assigned
            assigned.add(target)
            for key, value in row.items():
                if key not in slot:
                    continue
                slot[key] = value if overwrite else slot[key] + value
        return True

    def snapshot(self) -> dict:
        """The numbers `/api/usage` reports, in its own spelling."""
        return {
            "requests": self.requests,
            "failures": self.failures,
            "promptTokens": self.prompt_tokens,
            "completionTokens": self.completion_tokens,
            "cachedTokens": self.cached_tokens,
            # The share, not just the count: 20k cached out of 1M is noise, 20k
            # out of 25k is the cache doing its job.
            "cachedShare": round(self.cached_tokens / self.prompt_tokens, 3)
            if self.prompt_tokens
            else 0.0,
            "costUsd": round(self.cost_usd, 4),
            "costKnown": self.known_cost,
            "avgTtft": round(self.avg_ttft(), 2),
            "ttftSamples": self._ttft_count,
            "ttftMax": round(self._ttft_max, 2),
            "admissionWaitAvg": round(self._admission_wait_total / self._admission_wait_count, 3)
            if self._admission_wait_count
            else 0.0,
            "admissionWaitSamples": self._admission_wait_count,
            "admissionWaitMax": round(self._admission_wait_max, 3),
            "admissionTimeouts": self.admission_timeouts,
            "retries": self.retries,
            "retriesByStatus": dict(self._retries_by_status),
            "fallbacks": self.fallbacks,
            "local": self.local_answers,
            "blocked": self.blocked,
            "cancelled": self.cancelled,
            "truncated": self.truncated,
            "truncatedByTier": dict(self._truncated_by_tier),
            "byFinish": dict(self._by_finish),
            # How often the reply budget is the thing that ended the answer; a
            # rising share means the tier caps are too tight for real questions.
            "truncationRate": round(self.truncated / self.requests, 3) if self.requests else 0.0,
            "byTier": dict(self._by_tier),
            "byIntent": dict(self._by_intent),
            "byProvider": dict(self._by_provider),
            "byModel": {
                model: {
                    **slot,
                    "costUsd": round(slot["costUsd"], 4),
                    # A ratio in the row itself, so 'which model is failing' does
                    # not need a division on the page.
                    "failureRate": round(slot["failures"] / slot["requests"], 3)
                    if slot["requests"]
                    else 0.0,
                }
                for model, slot in self._by_model.items()
            },
        }
