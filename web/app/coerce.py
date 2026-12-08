"""Numeric coercion shared by the guard rails.

Every component in this package promises to *clamp* a bad setting rather than
refuse to start, and each one used to do that with ``max()`` on the raw value.
That works for a number and fails for anything else: ``max(1, None)`` raises
``TypeError``, ``int("x")`` raises ``ValueError``, and ``int(float("inf"))``
raises ``OverflowError``. The clamp runs after the crash that the clamp was
supposed to prevent.

These helpers take the value first and the fallback second, so a caller reads
the intent as "use this number, or this default when it is not one".
"""

from __future__ import annotations

import math

DEFAULT_COUNT = 128
DEFAULT_SECONDS = 30.0


def as_count(value: object, default: int = DEFAULT_COUNT, minimum: int = 0) -> int:
    """A whole number no smaller than ``minimum``; ``default`` when unusable."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return max(minimum, default)
    if isinstance(value, float) and not math.isfinite(value):
        return max(minimum, default)
    return max(minimum, int(value))


def as_seconds(value: object, default: float = DEFAULT_SECONDS, minimum: float = 0.0) -> float:
    """A finite non-negative duration; ``default`` when unusable."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return max(minimum, default)
    if not math.isfinite(value):
        return max(minimum, default)
    return max(minimum, float(value))


def as_ratio(
    value: object, default: float = 0.0, minimum: float = 0.0, maximum: float = 1.0
) -> float:
    """A finite fraction clipped to ``[minimum, maximum]``."""
    return min(maximum, as_seconds(value, default, minimum))
