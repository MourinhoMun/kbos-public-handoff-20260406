from __future__ import annotations

from pathlib import Path

import docx

from kboscli.ingest.adapters import ExtractedSegment, ExtractedText


class DOCXAdapter:
    name = "docx"

    def detect(self, path: Path) -> bool:
        return path.suffix.lower() == ".docx"

    def extract(self, path: Path) -> ExtractedText:
        d = docx.Document(str(path))
        segments: list[ExtractedSegment] = []
        for i, p in enumerate(d.paragraphs):
            t = (p.text or "").strip()
            if not t:
                continue
            segments.append(ExtractedSegment(text=t, locator={"paragraph": i + 1}))
        level = 2 if segments else 0
        return ExtractedText(segments=segments, level=level, title=None)
