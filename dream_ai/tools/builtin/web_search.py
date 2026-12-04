"""Instant-answer web search tool using the standard library only.

Calls the DuckDuckGo Instant Answer endpoint. The tool is disabled by default;
when the network is unreachable it raises a clear :class:`ToolError` instead of
crashing the agent loop.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Any

from ... import __version__
from ...exceptions import ToolError
from ..base import Tool

_TIMEOUT = 10
_ENDPOINT = "https://api.duckduckgo.com/"
MAX_QUERY_CHARS = 300
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
# The body is bounded, but a 2 MB abstract would still be forwarded to the
# model as one tool result and consume the whole reply budget.
MAX_ABSTRACT_CHARS = 800
MAX_TOPIC_CHARS = 200


class WebSearchTool(Tool):
    """Return a short instant answer and related topic summaries for a query."""

    @property
    def name(self) -> str:
        return "web_search"

    @property
    def description(self) -> str:
        return "Return a short instant answer and related topic summaries for a search query."

    @property
    def risk(self) -> str:
        return "protected"

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query.",
                }
            },
            "required": ["query"],
        }

    def run(self, query: str | None = None, **kwargs: Any) -> str:
        text = (query or "").strip()
        if not text:
            raise ToolError("web_search requires a non-empty 'query' argument.")

        payload = self._fetch(text)
        return self._format(text, payload)

    def _fetch(self, query: str) -> dict[str, Any]:
        if len(query) > MAX_QUERY_CHARS:
            raise ToolError(f"Search query must be at most {MAX_QUERY_CHARS} characters.")
        params = urllib.parse.urlencode(
            {"q": query, "format": "json", "no_html": "1", "t": "dreamai"}
        )
        url = f"{_ENDPOINT}?{params}"
        request = urllib.request.Request(url, headers={"User-Agent": f"DreamAI/{__version__}"})
        try:
            with urllib.request.urlopen(request, timeout=_TIMEOUT) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
                if len(raw) > MAX_RESPONSE_BYTES:
                    raise ToolError("Search response was too large to use.")
                data = json.loads(raw.decode("utf-8"))
        except ToolError:
            # Our own limit check must keep its precise message; only genuine
            # transport/decode failures are described as unavailable.
            raise
        except Exception as exc:  # network, timeout, or decode failure
            raise ToolError(f"Web search is currently unavailable: {exc}") from exc
        return data if isinstance(data, dict) else {}

    @staticmethod
    def _format(query: str, payload: dict[str, Any]) -> str:
        lines = [f"Search: {query}"]

        abstract = str(payload.get("AbstractText") or "").strip()[:MAX_ABSTRACT_CHARS]
        if abstract:
            lines.append(f"Answer: {abstract}")

        topics = payload.get("RelatedTopics") or []
        if not isinstance(topics, list):
            topics = []
        summaries: list[str] = []
        for topic in topics:
            if isinstance(topic, dict) and topic.get("Text"):
                summaries.append("- " + str(topic["Text"])[:MAX_TOPIC_CHARS])
            if len(summaries) == 3:
                break
        lines.extend(summaries)

        if len(lines) == 1:
            lines.append("No instant answer found for this query.")
        return "\n".join(lines)
