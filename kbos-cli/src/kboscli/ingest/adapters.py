from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass
class ExtractedSegment:
    text: str
    locator: dict


@dataclass
class ExtractedText:
    segments: list[ExtractedSegment]
    level: int
    title: str | None = None
    warnings: list[str] | None = None

    @property
    def text(self) -> str:
        return "\n\n".join(s.text for s in self.segments).strip()


class SourceAdapter(Protocol):
    name: str

    def detect(self, path: Path) -> bool: ...

    def extract(self, path: Path) -> ExtractedText: ...
