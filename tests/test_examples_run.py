"""Every example must keep running; they are the documented quickstart."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = sorted((ROOT / "examples").glob("*.py"))


def test_the_examples_directory_is_not_empty():
    assert EXAMPLES, "examples/ holds the quickstart; it must not be empty"


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda path: path.name)
def test_an_example_runs_offline(example):
    # The examples use the offline provider, so this needs no key and no network.
    done = subprocess.run(
        [sys.executable, str(example)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
        # The return code is asserted below with stderr attached; check=False
        # records that the assertion is deliberate rather than omitted.
        check=False,
    )

    assert done.returncode == 0, done.stderr
    assert done.stdout.strip(), f"{example.name} printed nothing"
