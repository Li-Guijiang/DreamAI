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

    with pytest.raises(ToolError) as caught:
        tool.run("hello")
    # The precise size failure must not be rewritten as a network outage.
    assert str(caught.value) == "Search response was too large to use."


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


def test_an_oversized_abstract_is_truncated():
    from dream_ai.tools.builtin.web_search import MAX_ABSTRACT_CHARS

    result = web_search.WebSearchTool._format("q", {"AbstractText": "x" * 100_000})

    assert len(result) < MAX_ABSTRACT_CHARS + 20
    assert "[truncated]" not in result  # a plain cut, with no misleading marker


def test_a_malformed_topic_list_cannot_expand_the_result():
    result = web_search.WebSearchTool._format("q", {"RelatedTopics": "x" * 100_000})

    assert len(result) < 200
    assert "No instant answer" in result


def test_topic_text_is_bounded():
    from dream_ai.tools.builtin.web_search import MAX_TOPIC_CHARS

    result = web_search.WebSearchTool._format(
        "q", {"RelatedTopics": [{"Text": "y" * 5000} for _ in range(10)]}
    )

    assert len([line for line in result.splitlines() if line.startswith("- ")]) == 3
    assert all(
        len(line) <= MAX_TOPIC_CHARS + 2 for line in result.splitlines() if line.startswith("- ")
    )
