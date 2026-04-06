from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path

from rich.console import Console

from kboscli.commands import index_cmd
from kboscli.config import load_config
from kboscli.index.db import get_db
from kboscli.ingest.utils import sha256_file
from kboscli.web.pubmed import fetch_abstracts, fetch_summaries, search_pmids
from kboscli.workspace import Workspace


console = Console()


def _parse_years(since: str) -> int:
    s = since.strip().lower()
    if s.endswith("y"):
        try:
            return int(s[:-1])
        except Exception:
            return 5
    try:
        return int(s)
    except Exception:
        return 5


def run(ws: Workspace, query: str, max_results: int, since: str, yes: bool) -> None:
    cfg = load_config(ws.root / "agent.yml")
    web = cfg.get("web", {})

    if not bool(web.get("enabled", False)):
        # Allow pubmed command even when web.enabled=false, but require explicit confirmation.
        if web.get("require_confirm", True) and not yes:
            console.print("Network access is disabled by default. Re-run with --yes to confirm PubMed fetch.")
            raise SystemExit(2)

    years = _parse_years(since)
    pubcfg = web.get("pubmed", {})
    tool = str(pubcfg.get("tool_name", "kboscli"))
    email = str(pubcfg.get("email", ""))
    qps = float(pubcfg.get("rate_limit_qps", 2.0))

    pmids = search_pmids(query=query, retmax=max_results, years=years, tool=tool, email=email, qps=qps)
    if not pmids:
        console.print("No PubMed results")
        return

    recs = fetch_summaries(pmids=pmids, tool=tool, email=email, qps=qps)
    abs_map = fetch_abstracts(pmids=pmids, tool=tool, email=email, qps=qps)

    out_dir = ws.library_dir / "web" / "pubmed"
    out_dir.mkdir(parents=True, exist_ok=True)

    db = get_db(ws.index_dir)
    conn = db.connect()
    now = datetime.now().isoformat(timespec="seconds")

    try:
        for r in recs:
            md = []
            md.append(f"# {r.title}\n")
            md.append(f"- PMID: {r.pmid}")
            if r.doi:
                md.append(f"- DOI: {r.doi}")
            if r.journal:
                md.append(f"- Journal: {r.journal}")
            if r.pubdate:
                md.append(f"- PubDate: {r.pubdate}")
            if r.authors:
                md.append(f"- Authors: {', '.join(r.authors)}")
            md.append(f"- URL: {r.url}\n")

            if abs_map.get(r.pmid):
                md.append("## Abstract (raw efetch)\n")
                md.append(abs_map[r.pmid])

            md_text = "\n".join(md).strip() + "\n"

            md_path = out_dir / f"{r.pmid}.md"
            md_path.write_text(md_text, encoding="utf-8")

            json_path = out_dir / f"{r.pmid}.json"
            json_path.write_text(json.dumps(r.__dict__, ensure_ascii=True, indent=2), encoding="utf-8")

            sha = sha256_file(md_path)
            row = conn.execute("SELECT uid FROM documents WHERE sha256=?", (sha,)).fetchone()
            if row is not None:
                continue

            uid = f"doc_{uuid.uuid4().hex}"
            rel = str(ws.rel(md_path))
            conn.execute(
                """
                INSERT INTO documents(uid, rel_path, source_type, content_type, sha256, added_at, title, meta_json, extract_status, extract_level, error)
                VALUES(?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    uid,
                    rel,
                    "web_page",
                    "pubmed",
                    sha,
                    now,
                    r.title,
                    json.dumps({"pmid": r.pmid, "url": r.url}, ensure_ascii=True),
                    "pending",
                    0,
                    None,
                ),
            )

        conn.commit()

    finally:
        conn.close()

    console.print(f"Fetched {len(recs)} PubMed records into {ws.rel(out_dir)}")
    # Index the new docs.
    index_cmd.run(ws, incremental=True, rebuild_vector=False)
