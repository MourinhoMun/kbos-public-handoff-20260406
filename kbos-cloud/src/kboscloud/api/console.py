from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse

from kboscloud.api.auth import require_user
from kboscloud.db.sqlite import DB


router = APIRouter(tags=["console"])


def _db(request: Request) -> DB:
    return request.app.state.db


@router.get("/runs/{run_id}", response_class=HTMLResponse)
def run_page(run_id: str, request: Request, user_id: int = Depends(require_user)):
    db = _db(request)
    conn = db.connect()
    try:
        row = conn.execute(
            "SELECT kind, created_at, payload_json FROM events WHERE user_id=? AND json_extract(payload_json, '$.run_id')=? ORDER BY created_at DESC LIMIT 1",
            (user_id, run_id),
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        raise HTTPException(status_code=404, detail="run not found")

    payload = {}
    try:
        payload = json.loads(row["payload_json"]) or {}
    except Exception:
        payload = {}

    body = f"""<!doctype html>
<html><head><meta charset='utf-8'><title>KBOS Run {run_id}</title></head>
<body style='font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial; max-width: 900px; margin: 40px auto;'>
<h1>KBOS Run</h1>
<p><b>run_id</b>: {run_id}</p>
<p><b>last_event_kind</b>: {row['kind']}</p>
<p><b>created_at</b>: {row['created_at']}</p>
<pre style='background:#f6f6f6; padding:12px; border-radius:8px; overflow:auto'>{json.dumps(payload, ensure_ascii=True, indent=2)}</pre>
</body></html>"""

    return HTMLResponse(body)
