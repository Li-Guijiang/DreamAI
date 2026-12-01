"""A restored snapshot must not be able to exhaust the process."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.stats import (  # noqa: E402
    _MAP_FIELDS,
    _NUMBER_FIELDS,
    MAX_SNAPSHOT_MAP_ITEMS,
    MAX_SNAPSHOT_MODELS,
    UsageStats,
)


def valid_counters() -> dict:
    data = {name: 0 for name in _NUMBER_FIELDS}
    data["known_cost"] = True
    for name in _MAP_FIELDS:
        data[name] = {}
    data["_by_model"] = {}
    return data


def test_an_oversized_counter_map_is_rejected():
    data = valid_counters()
    data["_by_tier"] = {f"key-{i}": 1 for i in range(MAX_SNAPSHOT_MAP_ITEMS + 1)}

    assert UsageStats().import_counters(data) is False


def test_an_oversized_model_table_is_rejected():
    data = valid_counters()
    data["_by_model"] = {
        f"model-{i}": {"requests": 1} for i in range(MAX_SNAPSHOT_MODELS + 1)
    }

    assert UsageStats().import_counters(data) is False


def test_a_map_at_the_limit_is_accepted():
    data = valid_counters()
    data["_by_tier"] = {f"key-{i}": 1 for i in range(MAX_SNAPSHOT_MAP_ITEMS)}

    assert UsageStats().import_counters(data) is True


def test_a_rejected_snapshot_does_not_partially_restore():
    stats = UsageStats()
    stats.record_turn("m", provider="free")
    before = stats.export_counters()
    data = valid_counters()
    data["_by_tier"] = {f"key-{i}": 1 for i in range(MAX_SNAPSHOT_MAP_ITEMS + 1)}

    assert stats.import_counters(data) is False
    assert stats.export_counters() == before
