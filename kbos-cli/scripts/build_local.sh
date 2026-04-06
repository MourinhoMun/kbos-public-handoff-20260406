#!/usr/bin/env bash
set -euo pipefail

# Local build script for macOS/Linux.
# Produces a single-file executable under dist/.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

python3 -m pip install -U pip >/dev/null
python3 -m pip install -e ".[build]" >/dev/null

# Clean previous builds
rm -rf build dist *.spec || true

pyinstaller \
  --noconfirm \
  --clean \
  --onefile \
  --name kbos \
  kbos_entry.py

echo "Built: $ROOT_DIR/dist/kbos"
