from __future__ import annotations

import json
from dataclasses import dataclass

from rich.console import Console
from rich.table import Table

from kboscli.config import load_config
from kboscli.index.db import get_db
from kboscli.index.paths import hnsw_index_path
from kboscli.index.vector import embed_texts
from kboscli.workspace import Workspace


console = Console()


@dataclass
class SearchHit:
    chunk_id: int
    fused: float
    fts: float | None
    vector: float | None
    text: str
    locator: dict
    doc_uid: str
    doc_rel_path: str
    doc_title: str | None


def _fts_search(conn, query: str, k: int) -> dict[int, float]:
    # bm25 returns lower-is-better values; we convert to higher-is-better.
    rows = conn.execute(
        """
        SELECT rowid AS id, bm25(chunks_fts) AS bm25
        FROM chunks_fts
        WHERE chunks_fts MATCH ?
        ORDER BY bm25
        LIMIT ?
        """,
        (query, k),
    ).fetchall()

    out: dict[int, float] = {}
    for r in rows:
        bm = float(r["bm25"])
        out[int(r["id"])] = 1.0 / (1.0 + max(0.0, bm))
    return out


def _vector_search(ws: Workspace, conn, query: str, k: int, emb_model: str, space: str, ef_search: int) -> dict[int, float]:
    p = hnsw_index_path(ws.index_dir)
    if not p.exists():
        return {}

    # Infer dim from any existing chunk.
    row = conn.execute(
        "SELECT embedding_dim FROM chunks WHERE embedding_status='ok' AND embedding_model=? LIMIT 1",
        (emb_model,),
    ).fetchone()
    if row is None or row["embedding_dim"] is None:
        return {}

    dim = int(row["embedding_dim"])

    import hnswlib
    import numpy as np

    idx = hnswlib.Index(space=space, dim=dim)
    idx.load_index(str(p))

    count = idx.get_current_count()
    if count <= 0:
        return {}

    k2 = min(int(k), int(count))
    # HNSW requires ef >= k for stable queries.
    idx.set_ef(max(int(ef_search), k2))

    qv = next(iter(embed_texts(ws.index_dir, emb_model, [query])))
    labels, dists = idx.knn_query(np.asarray([qv], dtype="float32"), k=k2)

    out: dict[int, float] = {}
    for lab, dist in zip(labels[0].tolist(), dists[0].tolist()):
        out[int(lab)] = 1.0 / (1.0 + float(dist))
    return out


def run(ws: Workspace, query: str, k: int, mode: str) -> list[SearchHit]:
    if mode not in {"fts", "vector", "hybrid"}:
        raise SystemExit("--mode must be fts|vector|hybrid")

    cfg = load_config(ws.root / "agent.yml")
    emb_model = str(cfg.get("models", {}).get("embeddings", {}).get("model", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"))
    weights = cfg.get("search", {}).get("hybrid", {})
    w_fts = float(weights.get("weight_fts", 0.45))
    w_vec = float(weights.get("weight_vector", 0.55))

    hnsw_cfg = cfg.get("vector", {}).get("hnsw", {})
    space = str(hnsw_cfg.get("space", "cosine"))
    ef_search = int(hnsw_cfg.get("ef_search", 80))

    db = get_db(ws.index_dir)
    conn = db.connect()

    try:
        fts_scores = _fts_search(conn, query, k=k * 4) if mode in {"fts", "hybrid"} else {}
        vec_scores = (
            _vector_search(ws, conn, query, k=k * 4, emb_model=emb_model, space=space, ef_search=ef_search)
            if mode in {"vector", "hybrid"}
            else {}
        )

        all_ids = set(fts_scores) | set(vec_scores)
        if not all_ids:
            return []

        hits: list[SearchHit] = []
        for cid in all_ids:
            fs = fts_scores.get(cid)
            vs = vec_scores.get(cid)
            if mode == "fts":
                fused = fs or 0.0
            elif mode == "vector":
                fused = vs or 0.0
            else:
                fused = (w_fts * (fs or 0.0)) + (w_vec * (vs or 0.0))

            row = conn.execute(
                """
                SELECT c.id, c.text, c.locator_json, d.uid AS doc_uid, d.rel_path, d.title
                FROM chunks c
                JOIN documents d ON d.uid=c.document_uid
                WHERE c.id=?
                """,
                (cid,),
            ).fetchone()
            if row is None:
                continue

            loc = {}
            try:
                loc = json.loads(row["locator_json"]) or {}
            except Exception:
                loc = {}

            hits.append(
                SearchHit(
                    chunk_id=int(row["id"]),
                    fused=float(fused),
                    fts=float(fs) if fs is not None else None,
                    vector=float(vs) if vs is not None else None,
                    text=str(row["text"]),
                    locator=loc,
                    doc_uid=str(row["doc_uid"]),
                    doc_rel_path=str(row["rel_path"]),
                    doc_title=row["title"],
                )
            )

        hits.sort(key=lambda h: h.fused, reverse=True)
        return hits[:k]

    finally:
        conn.close()


def _format_cite(doc_rel: str, locator: dict) -> str:
    parts = [doc_rel]
    if "page_start" in locator:
        parts.append(f"p.{locator.get('page_start')}")
    if "paragraph" in locator:
        parts.append(f"para.{locator.get('paragraph')}")
    return ":".join(parts)


def render_results(ws: Workspace, hits: list[SearchHit], cite: bool) -> None:
    if not hits:
        console.print("No results")
        return

    table = Table(title="Search results")
    table.add_column("#", style="dim", width=4)
    table.add_column("Score", width=8)
    table.add_column("Citation" if cite else "Doc", overflow="fold")
    table.add_column("Snippet", overflow="fold")

    for i, h in enumerate(hits, start=1):
        cite_str = _format_cite(h.doc_rel_path, h.locator) if cite else h.doc_rel_path
        snippet = h.text.replace("\n", " ").strip()
        if len(snippet) > 220:
            snippet = snippet[:220] + "..."
        table.add_row(str(i), f"{h.fused:.3f}", cite_str, snippet)

    console.print(table)
