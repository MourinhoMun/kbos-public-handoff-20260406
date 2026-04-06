from __future__ import annotations

from pathlib import Path

import trafilatura
from bs4 import BeautifulSoup

from kboscli.ingest.adapters import ExtractedSegment, ExtractedText


class HTMLAdapter:
    name = "html"

    def detect(self, path: Path) -> bool:
        return path.suffix.lower() in {".html", ".htm"}

    def extract(self, path: Path) -> ExtractedText:
        raw = path.read_text(encoding="utf-8", errors="ignore")
        title = None
        try:
            soup = BeautifulSoup(raw, "html.parser")
            if soup.title and soup.title.string:
                title = soup.title.string.strip()
        except Exception:
            title = None

        # Trafilatura returns cleaned text.
        txt = (trafilatura.extract(raw) or "").strip()
        segs = [ExtractedSegment(text=txt, locator={})] if txt else []
        level = 1 if segs else 0
        return ExtractedText(segments=segs, level=level, title=title)
