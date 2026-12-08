"""Long-term user preferences remembered across sessions.

Preferences are stored separately from the conversation history so they survive
a cleared session and can be injected into the system prompt for every reply.
"""

from __future__ import annotations

from pathlib import Path

from ..exceptions import DreamAIError
from .storage import read_json, write_json_atomic


class PreferenceMemory:
    #: The prompt grows with every note, and the prompt is paid for on every
    #: request. 200 short facts is roughly the point where the block starts to
    #: cost more than it returns.
    MAX_NOTES = 200
    # A 100 KB "preference" would be paid for on every future turn. The dossier
    # caps a note at 1200 characters; preferences use the same order of size.
    MAX_NOTE_CHARS = 1200

    """A de-duplicated list of remembered user preferences."""

    def __init__(self, file_path: Path | str | None = None) -> None:
        self._file = Path(file_path) if file_path is not None else None
        self._notes: list[str] = self._load()

    def remember(self, text: str) -> None:
        """Record a preference, ignoring duplicates and blank input."""
        # ``text.split()`` raises on None or a number; the documented refusal
        # for blank input is a DreamAIError, and a non-string is the same case.
        if not isinstance(text, str):
            raise DreamAIError("Preference text cannot be empty.")
        note = " ".join(text.split())[: self.MAX_NOTE_CHARS]
        if not note:
            raise DreamAIError("Preference text cannot be empty.")
        if note in self._notes:
            return
        if len(self._notes) >= self.MAX_NOTES:
            raise DreamAIError(
                f"记忆已满（上限 {self.MAX_NOTES} 条），请先用【清空档案】或 /forget 清理。"
            )
        self._notes.append(note)
        self._save()

    def list(self) -> list[str]:
        """Return a copy of the remembered preferences."""
        return list(self._notes)

    def forget(self) -> None:
        """Clear all remembered preferences."""
        self._notes = []
        self._save()

    def system_context(self) -> str:
        """Render preferences as a system-prompt section, or empty when none."""
        if not self._notes:
            return ""
        lines = "\n".join(f"- {note}" for note in self._notes)
        return (
            "Remember the following user preferences and account for them "
            "naturally in your replies:\n" + lines
        )

    def _load(self) -> list[str]:
        if self._file is None:
            return []
        data = read_json(self._file, {})
        if not isinstance(data, dict):
            return []
        saved = data.get("preferences", [])
        if not isinstance(saved, list):
            return []
        notes: list[str] = []
        for item in saved:
            # Only strings are preferences. A hand-edited file could otherwise
            # place millions of entries in the system prompt on every turn.
            if not isinstance(item, str):
                continue
            note = " ".join(item.split())[: self.MAX_NOTE_CHARS]
            if note and note not in notes:
                notes.append(note)
            if len(notes) >= self.MAX_NOTES:
                break
        return notes

    def _save(self) -> None:
        if self._file is None:
            return
        write_json_atomic(self._file, {"preferences": self._notes})
