from __future__ import annotations

from pathlib import Path

from kboscli.ingest.adapters import ExtractedSegment, ExtractedText


class ImageAdapter:
    name = "image"

    def detect(self, path: Path) -> bool:
        return path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"}

    def extract(self, path: Path) -> ExtractedText:
        # MVP: store file; no OCR.
        return ExtractedText(segments=[], level=0, title=None, warnings=["ocr_not_enabled"])
