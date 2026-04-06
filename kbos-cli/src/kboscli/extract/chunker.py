from __future__ import annotations

import hashlib
from dataclasses import dataclass

from kboscli.ingest.adapters import ExtractedSegment


@dataclass
class Chunk:
    text: str
    locator: dict
    text_sha256: str


def _sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8", errors="ignore")).hexdigest()


def chunk_segments(segments: list[ExtractedSegment], max_chars: int, overlap_chars: int) -> list[Chunk]:
    chunks: list[Chunk] = []

    for seg in segments:
        t = (seg.text or "").strip()
        if not t:
            continue

        start = 0
        n = len(t)
        idx = 0
        while start < n:
            end = min(n, start + max_chars)
            piece = t[start:end].strip()
            if piece:
                loc = dict(seg.locator)
                loc.update({"seg_offset_start": start, "seg_offset_end": end, "seg_index": idx})
                chunks.append(Chunk(text=piece, locator=loc, text_sha256=_sha256_text(piece)))
            idx += 1
            if end >= n:
                break
            start = max(0, end - overlap_chars)

    return chunks
