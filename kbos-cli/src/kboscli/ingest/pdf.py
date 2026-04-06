from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from kboscli.ingest.adapters import ExtractedSegment, ExtractedText


class PDFAdapter:
    name = "pdf"

    def detect(self, path: Path) -> bool:
        return path.suffix.lower() == ".pdf"

    def extract(self, path: Path) -> ExtractedText:
        reader = PdfReader(str(path))
        segments: list[ExtractedSegment] = []
        title = None
        try:
            if reader.metadata and reader.metadata.title:
                title = str(reader.metadata.title)
        except Exception:
            title = None

        for i, page in enumerate(reader.pages):
            txt = (page.extract_text() or "").strip()
            if not txt:
                continue
            segments.append(ExtractedSegment(text=txt, locator={"page_start": i + 1, "page_end": i + 1}))

        level = 2 if segments else 0
        return ExtractedText(segments=segments, level=level, title=title)
