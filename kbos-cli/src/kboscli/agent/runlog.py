from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from kboscli.index.db import get_db
from kboscli.workspace import Workspace


@dataclass
class RunContext:
    uid: str
    dir: Path


def start_run(ws: Workspace, request_text: str, plan: dict, status: str = "running") -> RunContext:
    run_uid = f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
    run_dir = ws.runs_dir / run_uid
    run_dir.mkdir(parents=True, exist_ok=True)

    (run_dir / "request.txt").write_text(request_text.strip() + "\n", encoding="utf-8")
    (run_dir / "plan.json").write_text(json.dumps(plan, ensure_ascii=True, indent=2), encoding="utf-8")

    ws.current_run_file.write_text(run_uid, encoding="utf-8")

    db = get_db(ws.index_dir)
    conn = db.connect()
    try:
        conn.execute(
            "INSERT INTO runs(uid, request_text, plan_json, started_at, status) VALUES(?,?,?,?,?)",
            (run_uid, request_text, json.dumps(plan, ensure_ascii=True), datetime.now().isoformat(timespec="seconds"), status),
        )
        conn.commit()
    finally:
        conn.close()

    return RunContext(uid=run_uid, dir=run_dir)


def trace(run: RunContext, step_id: str, event: str, message: str, data: dict | None = None) -> None:
    payload = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "run_id": run.uid,
        "step_id": step_id,
        "event": event,
        "message": message,
        "data": data or {},
    }
    with (run.dir / "trace.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=True) + "\n")


def finish_run(ws: Workspace, run: RunContext, status: str, out_rel_dir: str | None = None, cost: dict | None = None) -> None:
    (run.dir / "cost.json").write_text(json.dumps(cost or {}, ensure_ascii=True, indent=2), encoding="utf-8")

    db = get_db(ws.index_dir)
    conn = db.connect()
    try:
        conn.execute(
            "UPDATE runs SET finished_at=?, status=?, out_rel_dir=?, cost_json=? WHERE uid=?",
            (
                datetime.now().isoformat(timespec="seconds"),
                status,
                out_rel_dir,
                json.dumps(cost or {}, ensure_ascii=True),
                run.uid,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    # Best-effort cloud notification (no file content upload).
    try:
        from kboscli.cloud import CloudClient, base_url_from_env, load_session

        sess = load_session(ws.root)
        if sess and sess.token:
            c = CloudClient(base_url=base_url_from_env(), token=sess.token)
            payload = {
                "kind": "run_finished",
                "device_id": None,
                "payload": {
                    "run_id": run.uid,
                    "status": status,
                    "out_rel_dir": out_rel_dir,
                },
            }
            c.ingest_event(payload)
    except Exception:
        pass
