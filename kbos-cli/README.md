# kbos-cli (MVP)

Workspace-native knowledge production agent for local-first research workflows (CN/EN mixed).

## Goals (MVP)

- Workdir protocol: `inbox/`, `library/`, `out/`, `runs/`, `index/`
- Multi-format ingest: pdf/docx/md/txt/html/images (images stored; OCR optional later)
- Hybrid search: SQLite FTS5 + vector search (fastembed + hnswlib); default embedding model: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`
- PubMed fetch (controlled network): save snapshots into `library/web/pubmed/`
- TUI: show current run step/progress + tail trace log

## Install (dev)

```bash
# If python3 -m venv fails on Ubuntu/Debian, install python3-venv first.
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e .
```

## Build (one-file binary)

macOS/Linux:

```bash
./scripts/build_local.sh
# output: dist/kbos
```

Windows (PowerShell):

```powershell
.\scripts\build_local.ps1
# output: dist\kbos.exe
```

## Quick start

```bash
kbos init /path/to/workdir
cd /path/to/workdir
kbos add ~/Downloads/paper.pdf --to library --copy
kbos index
kbos search "bariatric surgery complication" -k 8 --mode hybrid
kbos pubmed "bariatric surgery complication" --max 5 --yes
kbos review "腹壁整形术后并发症综述" --style academic
kbos tui

# Two-stage agent (plan -> run)
RID=$(kbos plan "术后感染风险因素综述" --planner heuristic | tail -n 2 | head -n 1 | awk '{print $3}')
kbos run --run "$RID"
```

## Notes

- Networking is disabled by default; use `--web pubmed` or enable in `agent.yml`.
- LLM drafting is intentionally stubbed in MVP; generated docs are grounded outlines with citations.
