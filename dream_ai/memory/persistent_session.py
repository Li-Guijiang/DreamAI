"""Persistent session history backed by a JSON file.

The system prompt stays in memory (it is recomposed on startup); only the
user/assistant turns are written to disk so the conversation can be restored
after the process exits.
"""

from __future__ import annotations

from pathlib import Path

from ..providers.local import DEMO_PREFIX
from .base import Memory
from .session_memory import InMemorySessionMemory
from .storage import read_json, write_json_atomic

# A hand-edited file within the 8 MB size limit can still hold tens of thousands
# of short turns. Keep the restored history to the tail the agent would send
# anyway; older turns are folded into a digest at request time.
MAX_RESTORED_TURNS = 200


def _is_demo_reply(message: dict[str, str]) -> bool:
    """True for an offline placeholder assistant reply that must not persist."""
    return message.get("role") == "assistant" and (message.get("content") or "").strip().startswith(
        DEMO_PREFIX
    )


class PersistentSessionMemory(Memory):
    """Session history that survives restarts through a JSON file."""

    def __init__(
        self,
        system_prompt: str | None = None,
        file_path: Path | str | None = None,
    ) -> None:
        self._core = InMemorySessionMemory(system_prompt)
        self._file = Path(file_path) if file_path is not None else None
        self._restore()

    def append(self, role: str, content: str) -> None:
        self._core.append(role, content)
        self._persist()

    def messages(self) -> list[dict[str, str]]:
        return self._core.messages()

    def clear(self) -> None:
        self._core.clear()
        self._persist()

    def set_system_prompt(self, system_prompt: str | None) -> None:
        """Replace the system prompt; it is only held in memory, never on disk."""
        self._core.set_system_prompt(system_prompt)

    def _restore(self) -> None:
        """Load previously saved user/assistant turns from disk.

        A file can be truncated, hand-edited or written by another version of
        the tool. Invalid shapes are skipped rather than raising during
        startup: a damaged history must not make the CLI unusable.
        """
        if self._file is None:
            return
        data = read_json(self._file, {})
        if not isinstance(data, dict):
            return
        messages = data.get("messages", [])
        if not isinstance(messages, list):
            return
        for message in messages[-MAX_RESTORED_TURNS:]:
            if not isinstance(message, dict):
                continue
            role = message.get("role")
            raw = message.get("content")
            if not isinstance(role, str) or not isinstance(raw, str):
                continue
            content = raw.strip()
            if role in {"user", "assistant"} and content and not _is_demo_reply(message):
                self._core.append(role, content)

    def _persist(self) -> None:
        """Write the saved turns (excluding the system prompt) to disk.

        Only the tail that `_restore` will read is written. Saving the whole
        history made the file grow without bound: once it crossed the 8 MB read
        limit, `read_json` returned its default and the next launch silently
        lost *every* turn - including the recent ones that were the only ones
        ever restored. Writing the tail also keeps each append O(200) instead of
        rewriting an ever larger file.
        """
        if self._file is None:
            return
        saved = [
            message
            for message in self.messages()
            if message["role"] != "system" and not _is_demo_reply(message)
        ][-MAX_RESTORED_TURNS:]
        write_json_atomic(self._file, {"messages": saved})
