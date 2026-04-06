#!/usr/bin/env bash
set -euo pipefail

# Quick end-to-end sanity check (Linux/macOS).

WORKDIR="${1:-/tmp/kbos-smoke}"
rm -rf "$WORKDIR"

kbos init "$WORKDIR"
cd "$WORKDIR"

printf "Hello 中文 English mix. Infection risk factors include ...\n" > note.txt
kbos add note.txt --to library --copy
kbos index --incremental
kbos search "感染 风险因素" -k 3 --mode hybrid
kbos review "术后感染风险因素综述" --style academic --web off
kbos status

echo "Smoke test OK: $WORKDIR"
