"""A malformed upstream must not be able to stream an unbounded SSE line."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

WEB = str(Path(__file__).resolve().parent.parent / "web")
if WEB not in sys.path:
    sys.path.insert(0, WEB)

from app import llm  # noqa: E402

LLMError = llm.LLMError


class FakeResponse:
    def __init__(self, lines: list[str]) -> None:
        self.status_code = 200
        self._lines = lines

    async def aread(self) -> bytes:
        return b""

    async def aiter_lines(self):
        for line in self._lines:
            yield line


class FakeStream:
    def __init__(self, lines: list[str]) -> None:
        self._lines = lines

    async def __aenter__(self):
        return FakeResponse(self._lines)

    async def __aexit__(self, *args):  # noqa: ANN002
        return False


class FakeClient:
    def __init__(self, lines: list[str]) -> None:
        self._lines = lines

    def stream(self, *args, **kwargs):
        return FakeStream(self._lines)


def collect(lines: list[str]) -> list[tuple[str, str]]:
    client = FakeClient(lines)

    async def run():
        original = llm.get_client
        llm.get_client = lambda: client
        try:
            return [
                item
                async for item in llm.stream_completion(
                    SimpleNamespace(kind="openai", base_url="https://example.test/v1"),
                    api_key="k",
                    model="m",
                    messages=[{"role": "user", "content": "hi"}],
                )
            ]
        finally:
            llm.get_client = original

    return asyncio.run(run())


def test_an_oversized_line_is_rejected_before_parsing():
    huge = "data: " + "x" * (llm.MAX_SSE_LINE_CHARS + 1)

    with pytest.raises(LLMError) as error:
        collect([huge, "data: [DONE]"])

    assert error.value.status_code == 502


def test_a_line_at_the_limit_is_still_processed():
    # A long but bounded comment line is ignored; the stream then ends cleanly.
    comment = ":" + "x" * (llm.MAX_SSE_LINE_CHARS - 1)

    assert collect([comment, "data: [DONE]"]) == []
