from __future__ import annotations

import os
import uuid
from datetime import datetime
from pathlib import Path

from rich.console import Console

from kboscli.index.db import get_db
from kboscli.ingest.utils import sha256_file, safe_copy
from kboscli.workspace import Workspace


console = Console()


def _iter_files(paths: list[Path]) -> list[Path]:
    out: list[Path] = []
    for p in paths:
        p = p.expanduser()
        if p.is_dir():
            for root, _, files in os.walk(p):
                for f in files:
                    fp = Path(root) / f
                    if fp.name.startswith("."):
                        continue
                    out.append(fp)
        else:
            out.append(p)
    return out


def _target_path(ws: Workspace, src: Path, area: str, sha: str) -> Path:
    # Keep original name; avoid collisions by suffixing short hash.
    name = src.name
    base = ws.inbox_dir if area == "inbox" else (ws.library_dir / "local")
    dst = base / name
    if dst.exists():
        stem = dst.stem
        dst = base / f"{stem}-{sha[:8]}{dst.suffix}"
    return dst


def run(ws: Workspace, paths: list[Path], to: str, copy: bool) -> None:
    if to not in {"inbox", "library"}:
        raise SystemExit("--to must be inbox|library")

    files = _iter_files(paths)
    if not files:
        console.print("No files found")
        return

    db = get_db(ws.index_dir)
    conn = db.connect()

    added = 0
    skipped = 0
    now = datetime.now().isoformat(timespec="seconds")

    try:
        for src in files:
            if not src.is_file():
                continue

            sha = sha256_file(src)

            # Dedupe by sha256.
            row = conn.execute("SELECT uid FROM documents WHERE sha256=?", (sha,)).fetchone()
            if row is not None:
                skipped += 1
                continue

            dst = src
            if copy:
                dst = _target_path(ws, src, to, sha)
                ws.ensure_within(dst)
                safe_copy(src, dst)

            rel_path = str(ws.rel(dst))
            uid = f"doc_{uuid.uuid4().hex}"
            content_type = src.suffix.lower().lstrip(".") or "unknown"

            conn.execute(
                """
                INSERT INTO documents(uid, rel_path, source_type, content_type, sha256, added_at, title, meta_json, extract_status, extract_level, error)
                VALUES(?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    uid,
                    rel_path,
                    "local_file",
                    content_type,
                    sha,
                    now,
                    None,
                    "{}",
                    "pending",
                    0,
                    None,
                ),
            )
            added += 1

        conn.commit()
    finally:
        conn.close()

    console.print(f"Added {added} documents; skipped {skipped} duplicates")
    console.print("Next: run `kbos index` to extract and index content.")
