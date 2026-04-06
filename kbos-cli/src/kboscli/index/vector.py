from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import hnswlib
from fastembed import TextEmbedding

from kboscli.index.paths import hnsw_index_path, hnsw_meta_path, models_dir


@dataclass
class VectorIndex:
    index_dir: Path
    embedding_model: str
    dim: int
    space: str
    M: int
    ef_construction: int
    ef_search: int

    def _ensure_dirs(self) -> None:
        (self.index_dir / "vectors").mkdir(parents=True, exist_ok=True)
        models_dir(self.index_dir).mkdir(parents=True, exist_ok=True)

    def _meta(self) -> dict:
        return {
            "schema_version": 1,
            "embedding_provider": "fastembed",
            "embedding_model": self.embedding_model,
            "dim": self.dim,
            "space": self.space,
            "hnsw": {
                "M": self.M,
                "ef_construction": self.ef_construction,
                "ef_search": self.ef_search,
            },
        }

    def write_meta(self, extra: dict | None = None) -> None:
        self._ensure_dirs()
        meta = self._meta()
        if extra:
            meta.update(extra)
        hnsw_meta_path(self.index_dir).write_text(json.dumps(meta, ensure_ascii=True, indent=2), encoding="utf-8")

    def load_or_create(self, max_elements: int) -> hnswlib.Index:
        self._ensure_dirs()
        p = hnsw_index_path(self.index_dir)
        idx = hnswlib.Index(space=self.space, dim=self.dim)
        if p.exists():
            # Validate meta; if config changed (model/dim/space), rebuild derived index.
            meta_ok = True
            mp = hnsw_meta_path(self.index_dir)
            if mp.exists():
                try:
                    meta = json.loads(mp.read_text(encoding="utf-8"))
                    meta_ok = (
                        str(meta.get("embedding_model")) == self.embedding_model
                        and int(meta.get("dim")) == int(self.dim)
                        and str(meta.get("space")) == self.space
                    )
                except Exception:
                    meta_ok = False
            else:
                meta_ok = False

            if not meta_ok:
                try:
                    p.unlink()
                except Exception:
                    pass
                try:
                    mp.unlink()
                except Exception:
                    pass
            else:
                idx.load_index(str(p))
                idx.set_ef(self.ef_search)
                return idx

        idx.init_index(max_elements=max_elements, ef_construction=self.ef_construction, M=self.M)
        idx.set_ef(self.ef_search)
        idx.set_num_threads(4)
        self.write_meta({"chunk_count": 0})
        idx.save_index(str(p))
        return idx

    def save(self, idx: hnswlib.Index) -> None:
        idx.save_index(str(hnsw_index_path(self.index_dir)))


def embed_texts(index_dir: Path, model: str, texts: Iterable[str]):
    # fastembed stores models under FASTEMBED_CACHE_PATH; set it per-workspace.
    import os

    os.environ.setdefault("FASTEMBED_CACHE_PATH", str(models_dir(index_dir)))
    emb = TextEmbedding(model_name=model)
    # Returns an iterator of numpy arrays.
    return emb.embed(texts)
