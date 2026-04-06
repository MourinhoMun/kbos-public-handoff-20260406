from __future__ import annotations

from pathlib import Path


def vectors_dir(index_dir: Path) -> Path:
    return index_dir / "vectors"


def hnsw_index_path(index_dir: Path) -> Path:
    return vectors_dir(index_dir) / "hnsw_chunks.bin"


def hnsw_meta_path(index_dir: Path) -> Path:
    return vectors_dir(index_dir) / "hnsw_meta.json"


def models_dir(index_dir: Path) -> Path:
    return index_dir / "models"
