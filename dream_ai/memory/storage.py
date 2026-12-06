"""Small JSON persistence helpers shared by memory backends.

Writes are atomic (temp file + replace) so an interrupted save cannot corrupt
an existing memory file.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def ensure_parent(path: Path) -> None:
    """Create the parent directory of ``path`` if it does not exist."""
    path.parent.mkdir(parents=True, exist_ok=True)


# A memory file should stay small. A truncated or externally corrupted file
# must not be loaded into memory wholesale on the next start.
MAX_MEMORY_FILE_BYTES = 8 * 1024 * 1024


def _reject_constant(value: str):
    """json hook: NaN and Infinity are not values this store ever writes."""
    raise ValueError(f"non-finite JSON constant: {value}")


def read_json(path: Path, default: Any) -> Any:
    """Read JSON from ``path``; return ``default`` when missing or malformed."""
    try:
        if path.stat().st_size > MAX_MEMORY_FILE_BYTES:
            return default
        # Strict parse, matching the strict writer: a file that carries NaN was
        # not written by this tool and must not quietly enter memory.
        return json.loads(path.read_text(encoding="utf-8"), parse_constant=_reject_constant)
    except (json.JSONDecodeError, OSError, ValueError):
        return default


def write_json_atomic(path: Path, payload: Any) -> None:
    """Write ``payload`` as UTF-8 JSON atomically via a temporary file."""
    ensure_parent(path)
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_text(
            # allow_nan=False keeps the file valid JSON: a stray NaN would be
            # written as the token NaN and silently drop every saved memory on
            # the next load (json.loads rejects it in strict mode).
            json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        os.replace(temporary, path)
    except (OSError, TypeError, ValueError):
        # A half-written temp file is not a memory file, but leaving it behind
        # is confusing during recovery and may hold stale private data.
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise
