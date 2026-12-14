"""Micro-benchmarks for the hottest pure-Python paths.

These are correctness guards in disguise: a change that turns a linear scan
into a quadratic one still returns the right answer, so no test catches it.
The limits here are deliberately loose (orders of magnitude, not percentages)
so a slower CI worker does not fail the build; they exist to stop a regression
that makes a common operation ten times more expensive.

Run directly:

    python web/tools/bench.py

No third-party package is needed, so the benchmark can run in the same minimal
environment as the delivery guards.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web"))

# Milliseconds for a fixed number of iterations. The ceilings are roughly
# an order of magnitude above a warm run on a modest machine.
CASES = {
    "tool_call_parse": (2000, 250),
    "cache_key": (3000, 200),
    "address_normalise": (3000, 150),
    "finish_normalise": (3000, 120),
    "price_lookup": (3000, 200),
}


def prepare():
    from app.cache import make_key
    from app.peer import normalise_address
    from app.pricing import format_cost

    from dream_ai.finish import normalise_finish
    from dream_ai.tools.parser import parse_tool_calls

    payload = "<<TOOL " + '{"name": "clock", "arguments": {"timezone": "UTC"}}' + " >>"
    return {
        "tool_call_parse": (lambda: parse_tool_calls(payload), 250),
        "cache_key": (
            lambda: make_key("openai", "model", [{"role": "user", "content": "你好"}], 0.5, 1024),
            200,
        ),
        "address_normalise": (lambda: normalise_address("::ffff:203.0.113.7"), 150),
        "finish_normalise": (lambda: normalise_finish("content_filter"), 120),
        "price_lookup": (lambda: format_cost(0.01234), 200),
    }


def measure(fn, iterations: int, repeats: int = 5) -> dict:
    samples: list[float] = []
    for _ in range(repeats):
        start = time.perf_counter()
        for _index in range(iterations):
            fn()
        samples.append((time.perf_counter() - start) * 1000 / iterations * 1000)
    return {
        "iterations": iterations,
        "median_us": round(statistics.median(samples), 2),
        "max_us": round(max(samples), 2),
    }


def check(root: Path = ROOT) -> dict:
    prepared = prepare()
    results = {}
    problems = []
    for name, (fn, ceiling_us) in prepared.items():
        measured = measure(fn, CASES[name][0])
        measured["ceiling_us"] = ceiling_us
        results[name] = measured
        if measured["median_us"] > ceiling_us:
            problems.append(f"{name}: {measured['median_us']} us exceeds {ceiling_us} us")
    return {"ok": not problems, "problems": problems, "results": results}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = check()
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for name, values in result["results"].items():
            print(f"{name:20} {values['median_us']:8.2f} us  (ceiling {values['ceiling_us']} us)")
        for problem in result["problems"]:
            print(f"  SLOW PATH: {problem}")
        print("bench: OK" if result["ok"] else "bench: FAILED")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
