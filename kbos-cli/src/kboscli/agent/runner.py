from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from slugify import slugify

from kboscli.agent.runlog import RunContext, finish_run, start_run, trace
from kboscli.commands.pubmed_cmd import run as pubmed_run
from kboscli.commands.search_cmd import SearchHit, run as search_run
from kboscli.commands.review_cmd import compose_review
from kboscli.config import load_config
from kboscli.index.db import get_db
from kboscli.workspace import Workspace


@dataclass
class RunOutputs:
    out_root: Path
    review_path: Path


def _default_out(ws: Workspace, topic: str, kind: str) -> Path:
    day = datetime.now().strftime("%Y-%m-%d")
    slug = slugify(topic)[:60] or "topic"
    return ws.out_dir / day / f"{kind}_{slug}"


def run_plan(ws: Workspace, request_text: str, plan: dict, *, create_run: bool = True, run_id: str | None = None) -> str:
    cfg = load_config(ws.root / "agent.yml")

    if create_run:
        run_ctx = start_run(ws, request_text=request_text, plan=plan, status="running")
    else:
        if not run_id:
            raise ValueError("run_id required when create_run=False")
        run_ctx = RunContext(uid=run_id, dir=ws.runs_dir / run_id)

        # Mark existing planned run as running.
        db = get_db(ws.index_dir)
        conn = db.connect()
        try:
            conn.execute("UPDATE runs SET status=? WHERE uid=?", ("running", run_id))
            conn.commit()
        finally:
            conn.close()

    try:
        kind = str(plan.get("kind") or "")
        if kind != "review":
            raise RuntimeError(f"Unsupported plan kind: {kind}")

        args = plan.get("args") or {}
        topic = str(args.get("topic") or plan.get("goal") or "").strip()
        style = str(args.get("style") or "academic")
        web = str(args.get("web") or "off")
        llm = str(args.get("llm") or "auto")

        if web == "pubmed":
            trace(run_ctx, "web", "start", "Fetching PubMed (plan)")
            pubmed_run(ws, query=topic, max_results=8, since="5y", yes=True)
            trace(run_ctx, "web", "done", "PubMed fetch complete")

        trace(run_ctx, "retrieve", "start", f"Searching local knowledge: {topic}")
        hits: list[SearchHit] = search_run(ws, query=topic, k=12, mode="hybrid")
        trace(run_ctx, "retrieve", "done", f"Retrieved {len(hits)} chunks")

        trace(run_ctx, "compose", "start", "Composing review")
        md = compose_review(ws, cfg, topic=topic, style=style, hits=hits, llm=llm)
        trace(run_ctx, "compose", "done", "Compose done")

        out_root = _default_out(ws, topic, kind)
        ws.ensure_within(out_root)
        out_root.mkdir(parents=True, exist_ok=True)

        review_path = out_root / "review.md"
        review_path.write_text(md, encoding="utf-8")

        sources = []
        for h in hits:
            sources.append(
                {
                    "doc_uid": h.doc_uid,
                    "doc_rel_path": h.doc_rel_path,
                    "locator": h.locator,
                    "chunk_id": h.chunk_id,
                    "score": h.fused,
                }
            )

        (out_root / "sources.json").write_text(json.dumps(sources, ensure_ascii=True, indent=2), encoding="utf-8")
        meta = {
            "topic": topic,
            "style": style,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "run_id": run_ctx.uid,
            "plan": plan,
        }
        (out_root / "meta.json").write_text(json.dumps(meta, ensure_ascii=True, indent=2), encoding="utf-8")

        # Audit sources into DB.
        db = get_db(ws.index_dir)
        conn = db.connect()
        try:
            for s in sources:
                conn.execute(
                    "INSERT OR IGNORE INTO run_sources(run_uid, source_kind, document_uid, url, locator_json, snippet_hash, captured_at) VALUES(?,?,?,?,?,?,?)",
                    (
                        run_ctx.uid,
                        "local_chunk",
                        str(s["doc_uid"]),
                        None,
                        json.dumps(s["locator"], ensure_ascii=True),
                        str(s["chunk_id"]),
                        datetime.now().isoformat(timespec="seconds"),
                    ),
                )
            conn.commit()
        finally:
            conn.close()

        trace(run_ctx, "archive", "done", f"Wrote output: {ws.rel(out_root)}")
        finish_run(ws, run_ctx, status="ok", out_rel_dir=str(ws.rel(out_root)))

        return run_ctx.uid

    except Exception as e:
        trace(run_ctx, "error", "exception", str(e))
        finish_run(ws, run_ctx, status="error")
        raise
