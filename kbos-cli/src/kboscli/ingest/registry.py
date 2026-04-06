from __future__ import annotations

from pathlib import Path

from kboscli.ingest.adapters import SourceAdapter
from kboscli.ingest.docx import DOCXAdapter
from kboscli.ingest.html import HTMLAdapter
from kboscli.ingest.image import ImageAdapter
from kboscli.ingest.pdf import PDFAdapter
from kboscli.ingest.pptx import PPTXAdapter
from kboscli.ingest.text import TextAdapter
from kboscli.ingest.xlsx import XLSXAdapter


ADAPTERS: list[SourceAdapter] = [
    PDFAdapter(),
    DOCXAdapter(),
    PPTXAdapter(),
    XLSXAdapter(),
    HTMLAdapter(),
    TextAdapter(),
    ImageAdapter(),
]


def pick_adapter(path: Path) -> SourceAdapter | None:
    for a in ADAPTERS:
        try:
            if a.detect(path):
                return a
        except Exception:
            continue
    return None
