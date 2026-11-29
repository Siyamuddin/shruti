#!/usr/bin/env bash
# Shared helpers; source this file rather than running it directly.
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
original_pwd="$PWD"
cd "$ROOT/backend"
PYTHON="$ROOT/backend/.venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  printf '%s\n' 'Run scripts/setup.sh first (or use --backend-only).' >&2
  exit 1
fi
