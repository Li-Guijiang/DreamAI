"""Contact masking must stay linear on long model answers."""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.owner_store import mask_contacts as web_mask  # noqa: E402

from dream_ai.identity import leaks_contact  # noqa: E402
from dream_ai.identity import mask_contacts as local_mask  # noqa: E402

# A 50 KB string of overlapping characters with no "@" is the worst case for
# the previous unbounded "+" pattern; it took ~2.4 s on a local run.
LONG_TEXT = "a." * 25000
TIME_BUDGET = 0.30


def test_local_masking_is_fast_without_at_signs():
    started = time.perf_counter()
    local_mask(LONG_TEXT)
    assert time.perf_counter() - started < TIME_BUDGET


def test_web_masking_is_fast_without_at_signs():
    started = time.perf_counter()
    web_mask(LONG_TEXT)
    assert time.perf_counter() - started < TIME_BUDGET


def test_both_surfaces_still_mask_real_contacts():
    text = "write to foo.bar@example.com or call 13800138000"

    assert "foo.bar@example.com" not in local_mask(text)
    assert "13800138000" not in local_mask(text)
    assert "foo.bar@example.com" not in web_mask(text)
    assert "13800138000" not in web_mask(text)


def test_leak_detection_agrees_with_masking():
    text = "contact me at foo.bar@example.com"

    assert leaks_contact(local_mask(text)) is False
    assert leaks_contact("plain answer with no contact") is False


def test_a_long_local_part_is_still_masked():
    text = "a" * 60 + "@example.com"

    assert "@example.com" not in local_mask(text)
