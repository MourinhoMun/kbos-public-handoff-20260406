from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path

from rich.console import Console
from rich.progress import Progress

from kboscli.config import load_config
from kboscli.extract.chunker import chunk_segments
from kboscli.index.db import get_db
from kboscli.index.paths import hnsw_index_path, hnsw_meta_path
from kboscli.index.vector import VectorIndex, embed_texts
from kboscli.ingest.registry import pick_adapter
from kboscli.workspace import Workspace


console = Console()


def _maybe_rebuild_vector(ws: Workspace, rebuild: bool) -> None:
    if not rebuild:
        return
    for p in [hnsw_index_path(ws.index_dir), hnsw_meta_path(ws.index_dir)]:
        if p.exists():
            p.unlink()


def run(ws: Workspace, incremental: bool, rebuild_vector: bool) -> None:
    cfg = load_config(ws.root / "agent.yml")
    chunk_cfg = cfg.get("indexing", {}).get("chunk", {})
    max_chars = int(chunk_cfg.get("max_chars", 1200))
    overlap_chars = int(chunk_cfg.get("overlap_chars", 150))

    emb_cfg = cfg.get("models", {}).get("embeddings", {})
    emb_model = str(emb_cfg.get("model", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"))

    vec_cfg = cfg.get("vector", {})
    vec_enabled = bool(vec_cfg.get("enabled", True))
    hnsw_cfg = vec_cfg.get("hnsw", {})
    space = str(hnsw_cfg.get("space", "cosine"))
    M = int(hnsw_cfg.get("M", 16))
    ef_construction = int(hnsw_cfg.get("ef_construction", 200))
    ef_search = int(hnsw_cfg.get("ef_search", 80))

    fts_enabled = bool(cfg.get("fts", {}).get("enabled", True))

    if (not incremental) and vec_enabled and (not rebuild_vector):
        console.print("WARN: full reindex without --rebuild-vector may leave stale vectors; consider rerun with --rebuild-vector")

    _maybe_rebuild_vector(ws, rebuild_vector)

    db = get_db(ws.index_dir)
    conn = db.connect()
    now = datetime.now().isoformat(timespec="seconds")

    # Pick docs to process.
    if incremental:
        docs = conn.execute(
            "SELECT * FROM documents WHERE extract_status IN ('pending','error','partial') ORDER BY added_at ASC"
        ).fetchall()
    else:
        docs = conn.execute("SELECT * FROM documents ORDER BY added_at ASC").fetchall()

    if not docs:
        console.print("Nothing to index")
        return

    # Precompute how many chunks we might add to size the vector index.
    idx = None
    vidx = None

    try:
        with Progress() as progress:
            task = progress.add_task("Indexing", total=len(docs))
            for d in docs:
                doc_uid = d["uid"]
                rel_path = d["rel_path"]
                abs_path = ws.root / rel_path

                adapter = pick_adapter(abs_path)
                if adapter is None:
                    # Avoid retry loops for unsupported file types.
                    conn.execute(
                        "UPDATE documents SET extract_status=?, extract_level=?, error=? WHERE uid=?",
                        ("unsupported", 0, "no_adapter", doc_uid),
                    )
                    conn.commit()
                    progress.advance(task)
                    continue

                try:
                    extracted = adapter.extract(abs_path)
                except Exception as e:
                    conn.execute(
                        "UPDATE documents SET extract_status=?, extract_level=?, error=? WHERE uid=?",
                        ("error", 0, str(e), doc_uid),
                    )
                    conn.commit()
                    progress.advance(task)
                    continue

                # Remove existing chunks for this document to keep indexing idempotent.
                rows = conn.execute("SELECT id FROM chunks WHERE document_uid=?", (doc_uid,)).fetchall()
                if rows:
                    ids = [r["id"] for r in rows]
                    conn.executemany("DELETE FROM chunks_fts WHERE rowid=?", [(i,) for i in ids])
                    conn.executemany("DELETE FROM chunks WHERE id=?", [(i,) for i in ids])
                    conn.commit()

                chunks = chunk_segments(extracted.segments, max_chars=max_chars, overlap_chars=overlap_chars)

                # Insert chunks.
                for ci, ch in enumerate(chunks):
                    chunk_uid = f"chunk_{uuid.uuid4().hex}"
                    cur = conn.execute(
                        """
                        INSERT INTO chunks(chunk_uid, document_uid, chunk_index, text, locator_json, text_sha256, tokens_est,
                                          embedding_dim, embedding_model, embedding_status, created_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?)
                        """,
                        (
                            chunk_uid,
                            doc_uid,
                            ci,
                            ch.text,
                            json.dumps(ch.locator, ensure_ascii=True),
                            ch.text_sha256,
                            0,
                            None,
                            emb_model if vec_enabled else None,
                            "pending" if vec_enabled else "ok",
                            now,
                        ),
                    )
                    chunk_rowid = cur.lastrowid
                    if fts_enabled:
                        conn.execute("INSERT INTO chunks_fts(rowid, text) VALUES(?,?)", (chunk_rowid, ch.text))

                conn.execute(
                    "UPDATE documents SET extract_status=?, extract_level=?, title=?, error=? WHERE uid=?",
                    ("ok", extracted.level, extracted.title, None, doc_uid),
                )
                conn.commit()

                progress.advance(task)

        # Vector embedding phase (batched across all pending chunks).
        if vec_enabled:
            pending = conn.execute(
                "SELECT id, text FROM chunks WHERE embedding_status='pending' AND embedding_model=? ORDER BY id ASC",
                (emb_model,),
            ).fetchall()

            if pending:
                texts = [r["text"] for r in pending]
                ids = [int(r["id"]) for r in pending]

                # Infer dim from the first embedding.
                emb_iter = embed_texts(ws.index_dir, emb_model, texts)

                # Materialize in chunks to avoid big memory. fastembed iterator yields numpy arrays.
                # We need to init/load HNSW index after we know dim.
                import numpy as np

                vecs = []
                vec_ids = []
                dim = None

                def flush():
                    nonlocal idx
                    if not vecs:
                        return
                    mat = np.vstack(vecs)
                    if idx.get_current_count() + mat.shape[0] > idx.get_max_elements():
                        idx.resize_index(idx.get_current_count() + mat.shape[0] + 1024)
                    idx.add_items(mat, vec_ids)
                    vecs.clear()
                    vec_ids.clear()

                for i, v in enumerate(emb_iter):
                    if dim is None:
                        dim = int(v.shape[0])
                        vidx = VectorIndex(
                            index_dir=ws.index_dir,
                            embedding_model=emb_model,
                            dim=dim,
                            space=space,
                            M=M,
                            ef_construction=ef_construction,
                            ef_search=ef_search,
                        )
                        idx = vidx.load_or_create(max_elements=max(2048, len(ids) + 2048))

                    vecs.append(v.reshape(1, -1))
                    vec_ids.append(ids[i])

                    if len(vecs) >= 64:
                        flush()

                flush()

                # Update embedding status.
                conn.executemany(
                    "UPDATE chunks SET embedding_status='ok', embedding_dim=?, embedding_model=? WHERE id=?",
                    [(dim, emb_model, cid) for cid in ids],
                )
                conn.commit()

                if idx is not None and vidx is not None:
                    vidx.save(idx)
                    vidx.write_meta({"chunk_count": idx.get_current_count()})

        console.print("Index complete")

    finally:
        conn.close()
