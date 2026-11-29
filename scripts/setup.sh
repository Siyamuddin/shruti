#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ "$#" -gt 1 || ( "$#" -eq 1 && "$1" != --backend-only ) ]]; then
  printf '%s\n' 'Usage: scripts/setup.sh [--backend-only]' >&2
  exit 2
fi
command -v uv >/dev/null || { printf '%s\n' 'Install uv, then rerun setup.' >&2; exit 1; }
mkdir -p "$ROOT/.cache/tmp"
export UV_CACHE_DIR="$ROOT/.cache/uv" npm_config_cache="$ROOT/.cache/npm"
export TMPDIR="$ROOT/.cache/tmp"
if ! uv python find 3.12 --no-python-downloads >/dev/null; then
  export UV_PYTHON_INSTALL_DIR="$ROOT/.cache/python"
  uv python install 3.12 --no-bin
fi
(cd "$ROOT/backend" && uv sync --locked --python 3.12 --no-python-downloads)
if [[ "${1:-}" != --backend-only ]]; then
  command -v npm >/dev/null || { printf '%s\n' 'Install Node.js 22 and npm, then rerun setup.' >&2; exit 1; }
  (cd "$ROOT/frontend" && npm ci --no-audit --no-fund && npm run build)
fi
