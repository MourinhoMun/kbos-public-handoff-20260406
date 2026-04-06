from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path


SCHEMA_SQL = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS documents (
  uid TEXT PRIMARY KEY,
  rel_path TEXT NOT NULL,
  source_type TEXT NOT NULL,
  content_type TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  added_at TEXT NOT NULL,
  title TEXT,
  meta_json TEXT NOT NULL DEFAULT '{}',
  extract_status TEXT NOT NULL,
  extract_level INTEGER NOT NULL DEFAULT 0,
  error TEXT
);

CREATE TABLE IF NOT EXISTS chunks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  chunk_uid TEXT NOT NULL UNIQUE,
  document_uid TEXT NOT NULL REFERENCES documents(uid),
  chunk_index INTEGER NOT NULL,
  text TEXT NOT NULL,
  locator_json TEXT NOT NULL DEFAULT '{}',
  text_sha256 TEXT NOT NULL,
  tokens_est INTEGER NOT NULL DEFAULT 0,
  embedding_dim INTEGER,
  embedding_model TEXT,
  embedding_status TEXT NOT NULL DEFAULT 'pending',
  created_at TEXT NOT NULL
);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
  text,
  content='chunks',
  content_rowid='id'
);

CREATE TABLE IF NOT EXISTS runs (
  uid TEXT PRIMARY KEY,
  request_text TEXT NOT NULL,
  plan_json TEXT NOT NULL,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  status TEXT NOT NULL,
  cost_json TEXT NOT NULL DEFAULT '{}',
  out_rel_dir TEXT
);

CREATE TABLE IF NOT EXISTS run_sources (
  run_uid TEXT NOT NULL REFERENCES runs(uid),
  source_kind TEXT NOT NULL,
  document_uid TEXT,
  url TEXT,
  locator_json TEXT NOT NULL DEFAULT '{}',
  snippet_hash TEXT,
  captured_at TEXT NOT NULL,
  PRIMARY KEY (run_uid, source_kind, document_uid, url, snippet_hash)
);
"""


@dataclass
class DB:
    path: Path

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def init(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = self.connect()
        try:
            conn.executescript(SCHEMA_SQL)
            conn.commit()
        finally:
            conn.close()


def get_db(index_dir: Path) -> DB:
    return DB(path=index_dir / "db.sqlite3")
