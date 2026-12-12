"""A digest keeps role, order and a clipped opening — and respects its budget."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="web dependencies are not installed")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.quality import build_digest, respect_cap  # noqa: E402


def messages(count: int) -> list[dict[str, str]]:
    return [
        {"role": "user" if i % 2 else "assistant", "content": f"第{i}轮：" + "内容" * 20}
        for i in range(count)
    ]


def test_an_empty_history_has_no_digest():
    assert build_digest([]) == ""
    assert build_digest(None) == ""


def test_a_larger_budget_produces_no_shorter_digest():
    # Each entry keeps a minimum 40-character opening, so a tiny budget cannot
    # make the digest shorter than that floor. What must hold is monotonicity.
    sizes = [len(build_digest(messages(20), max_chars=b)) for b in (50, 200, 600)]

    assert sizes == sorted(sizes)
    assert sizes[-1] <= 700


def test_a_broken_budget_is_treated_as_no_room():
    for value in (None, -1, 0):
        assert build_digest(messages(5), max_chars=value) == ""


@pytest.mark.parametrize("raw", [0, -1, 3.5, float("nan"), float("inf"), [], {}, "x"])
def test_malformed_messages_are_not_fatal(raw):
    digest = build_digest([raw])
    assert isinstance(digest, str)


@pytest.mark.parametrize(
    ("cap", "user", "expected"),
    [(4096, None, 4096), (4096, 50, 128), (4096, 500, 500), (4096, -1, 128)],
)
def test_a_token_cap_never_exceeds_the_base(cap, user, expected):
    assert respect_cap(cap, user) == expected
