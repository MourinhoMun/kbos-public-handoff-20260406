from __future__ import annotations

import json
from pathlib import Path

from rich.console import Console
from rich.panel import Panel

from kboscli.index.db import get_db
from kboscli.workspace import Workspace


console = Console()


def _read_current_run(ws: Workspace) -> str | None:
    p = ws.current_run_file
    if p.exists():
        rid = p.read_text(encoding="utf-8", errors="ignore").strip()
        return rid or None
    return None


def run(ws: Workspace, run_id: str | None) -> None:
    rid = run_id or _read_current_run(ws)
    if not rid:
        console.print("No run selected (no runs/.current).")
        return

    run_dir = ws.runs_dir / rid
    db = get_db(ws.index_dir)
    conn = db.connect()

    try:
        row = conn.execute("SELECT * FROM runs WHERE uid=?", (rid,)).fetchone()
    finally:
        conn.close()

    if row is None:
        console.print(f"Run not found in DB: {rid}")
        return

    info = {
        "run_id": rid,
        "status": row["status"],
        "started_at": row["started_at"],
        "finished_at": row["finished_at"],
        "out_rel_dir": row["out_rel_dir"],
    }

    console.print(Panel.fit(json.dumps(info, ensure_ascii=True, indent=2), title="Run"))

    trace_path = run_dir / "trace.jsonl"
    if trace_path.exists():
        lines = trace_path.read_text(encoding="utf-8", errors="ignore").splitlines()[-25:]
        console.print(Panel.fit("\n".join(lines), title="trace.jsonl (tail)"))
    else:
        console.print("No trace.jsonl yet")
