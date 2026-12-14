"""A malformed upstream chunk must be ignored, never crash the stream.

The adapters promise that a chunk the vendor should not have sent is dropped.
These cases are seeded, so a failure is reproducible rather than flaky.
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

import contextlib

from app.adapters import finish_from_chunk, parse_chunk, usage_from_chunk  # noqa: E402

SCALARS = [None, True, False, 0, -1, 1e308, float("inf"), float("nan"), "", "x", "9" * 40]
KEYS = (
    "choices",
    "delta",
    "candidates",
    "usage",
    "content",
    "finish_reason",
    "text",
    "message",
    "usageMetadata",
    "stop_reason",
    "finishReason",
)


def _value(rng: random.Random, depth: int = 0):
    roll = rng.random()
    if depth > 2 or roll < 0.5:
        return rng.choice(SCALARS)
    if roll < 0.75:
        return [_value(rng, depth + 1) for _ in range(rng.randint(0, 3))]
    return {rng.choice(KEYS): _value(rng, depth + 1) for _ in range(rng.randint(0, 3))}


CASES = []
_rng = random.Random(7)
for _ in range(60):
    CASES.append(json.dumps(_value(_rng), default=str))


@pytest.mark.parametrize("payload", CASES, ids=[f"shape-{index}" for index in range(len(CASES))])
@pytest.mark.parametrize("kind", ["openai", "anthropic", "google"])
def test_no_upstream_shape_raises(payload: str, kind: str) -> None:
    for event in ("content_block_delta", "message_delta", ""):
        # A vendor error frame is re-raised on purpose; everything else is data.
        with contextlib.suppress(ValueError):
            parse_chunk(kind, event, payload)
        finish_from_chunk(kind, event, payload)
        usage_from_chunk(kind, payload)
