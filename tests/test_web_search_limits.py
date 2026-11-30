"""The search tool must not fetch an unbounded response."""

from __future__ import annotations

import json

import pytest

from dream_ai.exceptions import ToolError
from dream_ai.tools.builtin import web_search


@pytest.fixture()
def tool():
    return web_search.WebSearchTool()


def test_an_overlong_query_is_rejected_before_network(tool, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("network must not be touched")

    monkeypatch.setattr(web_search.urllib.request, "urlopen", forbidden)

    with pytest.raises(ToolError, match="at most"):
        tool.run("x" * (web_search.MAX_QUERY_CHARS + 1))


def test_an_oversized_response_is_rejected(tool, monkeypatch):
    class FakeResponse:
        def read(self, limit=-1):
            return b"x" * (web_search.MAX_RESPONSE_BYTES + 1)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(
        web_search.urllib.request, "urlopen", lambda *args, **kwargs: FakeResponse()
    )

    with pytest.raises(ToolError, match="too large"):
        tool.run("hello")


def test_a_normal_response_is_formatted(tool, monkeypatch):
    payload = {
        "AbstractText": "short answer",
        "RelatedTopics": [{"Text": "topic one"}, {"Text": "topic two"}],
    }

    class FakeResponse:
        def read(self, limit=-1):
            return json.dumps(payload).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(
        web_search.urllib.request, "urlopen", lambda *args, **kwargs: FakeResponse()
    )

    result = tool.run("hello")

    assert "short answer" in result
    assert "topic one" in result
