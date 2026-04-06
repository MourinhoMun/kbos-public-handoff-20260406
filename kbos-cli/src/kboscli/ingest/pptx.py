from __future__ import annotations

from pathlib import Path

from pptx import Presentation

from kboscli.ingest.adapters import ExtractedSegment, ExtractedText


class PPTXAdapter:
    name = "pptx"

    def detect(self, path: Path) -> bool:
        return path.suffix.lower() == ".pptx"

    def extract(self, path: Path) -> ExtractedText:
        pres = Presentation(str(path))
        segments: list[ExtractedSegment] = []

        for i, slide in enumerate(pres.slides):
            parts: list[str] = []

            # Slide body text
            for shape in slide.shapes:
                if not hasattr(shape, "text"):
                    continue
                t = (shape.text or "").strip()
                if t:
                    parts.append(t)

            # Speaker notes (if present)
            try:
                notes = slide.notes_slide
                if notes and notes.notes_text_frame:
                    nt = (notes.notes_text_frame.text or "").strip()
                    if nt:
                        parts.append("[NOTES]\n" + nt)
            except Exception:
                pass

            text = "\n\n".join(parts).strip()
            if not text:
                continue

            segments.append(ExtractedSegment(text=text, locator={"slide": i + 1}))

        level = 2 if segments else 0
        return ExtractedText(segments=segments, level=level, title=None)
