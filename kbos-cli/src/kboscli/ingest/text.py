from __future__ import annotations

from pathlib import Path

from kboscli.ingest.adapters import ExtractedSegment, ExtractedText


class TextAdapter:
    name = "text"

    def detect(self, path: Path) -> bool:
        return path.suffix.lower() in {".md", ".txt"}

    def extract(self, path: Path) -> ExtractedText:
        text = (path.read_text(encoding="utf-8", errors="ignore") or "").strip()
        segs = [ExtractedSegment(text=text, locator={})] if text else []
        level = 1 if segs else 0
        return ExtractedText(segments=segs, level=level, title=None)
