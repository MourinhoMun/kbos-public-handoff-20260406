from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request

from kboscloud.api.auth import require_user
from kboscloud.api.models import EventIngestRequest
from kboscloud.db.sqlite import DB
from kboscloud.mail.smtp import SMTPConfig, send_email
from kboscloud.security.tokens import utc_now_iso


router = APIRouter(prefix="/v1/events", tags=["events"])


def _db(request: Request) -> DB:
    return request.app.state.db


def _smtp(request: Request) -> SMTPConfig:
    s = request.app.state.settings
    return SMTPConfig(
        host=s.smtp_host,
        port=s.smtp_port,
        user=s.smtp_user,
        password=s.smtp_pass,
        from_email=s.smtp_from,
        starttls=s.smtp_starttls,
    )


def _event_email_text(request: Request, *, kind: str, device_id: str | None, payload: dict) -> tuple[str, str]:
    base = request.app.state.settings.public_base_url
    run_id = str(payload.get("run_id") or "").strip()

    subject = f"KBOS Event: {kind}"

    lines: list[str] = []
    lines.append(f"kind: {kind}")
    if device_id:
        lines.append(f"device_id: {device_id}")
    if run_id:
        lines.append(f"run_id: {run_id}")
        lines.append(f"run_link: {base}/runs/{run_id}")

    # Safe summary fields only.
    for key in ["status", "out_rel_dir", "duration_seconds", "error"]:
        if key in payload:
            lines.append(f"{key}: {payload.get(key)}")

    lines.append("\n(Note: KBOS does not upload your local files or document contents.)")
    return subject, "\n".join(lines) + "\n"


@router.post("")
def ingest_event(req: EventIngestRequest, request: Request, user_id: int = Depends(require_user)):
    db = _db(request)
    conn = db.connect()
    try:
        now = utc_now_iso()
        conn.execute(
            "INSERT INTO events(user_id, device_id, kind, created_at, payload_json) VALUES(?,?,?,?,?)",
            (user_id, req.device_id, req.kind, now, json.dumps(req.payload, ensure_ascii=True)),
        )

        # update device last_seen if provided
        if req.device_id:
            conn.execute(
                "UPDATE devices SET last_seen_at=? WHERE user_id=? AND device_id=?",
                (now, user_id, req.device_id),
            )

        # Check notify settings
        u = conn.execute("SELECT notify_email, notify_enabled FROM users WHERE id=?", (user_id,)).fetchone()
        conn.commit()

    finally:
        conn.close()

    if u is not None and bool(u["notify_enabled"]):
        subject, text_body = _event_email_text(request, kind=req.kind, device_id=req.device_id, payload=req.payload)
        try:
            send_email(_smtp(request), to_email=str(u["notify_email"]), subject=subject, text_body=text_body)
        except Exception:
            # Don't break ingestion on email failures.
            pass

    return {"ok": True}
