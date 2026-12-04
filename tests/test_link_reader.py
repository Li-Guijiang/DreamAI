"""The link reader keeps its text extraction bounded before the final trim."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.main import MAX_READER_PARTS, _TextExtractor  # noqa: E402


def test_extraction_stops_collecting_fragments_at_the_cap():
    extractor = _TextExtractor()
    extractor.feed("".join(f"<p>word {i}</p>" for i in range(MAX_READER_PARTS + 100)))
    extractor.close()

    assert len(extractor.parts) == MAX_READER_PARTS


def test_a_very_long_title_is_bounded_while_parsing():
    extractor = _TextExtractor()
    extractor.feed(f"<title>{'x' * 5000}</title><p>body</p>")
    extractor.close()

    assert len(extractor.title) == 200
    assert extractor.parts == ["body"]


def test_script_text_is_not_returned():
    extractor = _TextExtractor()
    extractor.feed("<p>visible</p><script>secret</script><style>hidden</style><p>tail</p>")
    extractor.close()

    assert extractor.parts == ["visible", "tail"]
