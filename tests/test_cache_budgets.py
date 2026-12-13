"""The cache has two budgets and must respect both, whichever is hit first."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.cache import ResponseCache  # noqa: E402


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_a_stored_answer_is_returned_until_the_ttl_expires():
    clock = Clock()
    cache = ResponseCache(max_items=4, ttl=10, clock=clock)
    cache.put("k", "answer")

    assert cache.get("k") == "answer"
    clock.now += 11
    assert cache.get("k") is None
    assert cache.expired == 1


def test_the_entry_count_is_capped_by_least_recent_use():
    cache = ResponseCache(max_items=2, ttl=100)
    cache.put("a", "1")
    cache.put("b", "2")
    cache.get("a")
    cache.put("c", "3")

    assert cache.get("b") is None
    assert cache.get("a") == "1" and cache.get("c") == "3"
    assert cache.evictions >= 1


def test_an_answer_larger_than_the_byte_budget_is_not_stored():
    cache = ResponseCache(max_items=8, ttl=100, max_bytes=64)

    cache.put("big", "x" * 500)

    assert cache.get("big") is None


def test_the_byte_budget_evicts_before_the_item_budget():
    cache = ResponseCache(max_items=100, ttl=100, max_bytes=200)

    for index in range(6):
        cache.put(f"k{index}", "y" * 60)

    assert cache.byte_evictions >= 1


@pytest.mark.parametrize("max_items", [0, -1, 3.5, None])
def test_a_broken_item_budget_still_leaves_a_usable_cache(max_items):
    cache = ResponseCache(max_items=max_items, ttl=100)

    cache.put("k", "v")

    assert cache.get("k") == "v"


def test_zero_ttl_disables_the_cache():
    cache = ResponseCache(ttl=0)

    cache.put("k", "v")

    assert cache.enabled is False
    assert cache.get("k") is None
