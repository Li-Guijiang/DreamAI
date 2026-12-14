"""Hot paths stay within an order-of-magnitude performance envelope."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web" / "tools"))

import bench  # noqa: E402


def test_each_hot_path_has_a_declared_ceiling() -> None:
    assert len(bench.CASES) >= 5
    assert all(iterations > 0 and ceiling > 0 for iterations, ceiling in bench.CASES.values())


def test_the_published_hot_paths_stay_fast() -> None:
    result = bench.check()

    assert result["ok"] is True, result["problems"]
    assert len(result["results"]) == len(bench.CASES)
    for name, values in result["results"].items():
        assert values["median_us"] > 0, name
        assert values["max_us"] >= values["median_us"], name
