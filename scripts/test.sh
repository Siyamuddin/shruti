#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ "$#" -gt 1 || ( "$#" -eq 1 && "$1" != --backend-only ) ]]; then
  printf '%s\n' 'Usage: scripts/test.sh [--backend-only]' >&2
  exit 2
fi
mkdir -p "$ROOT/.cache/tmp"
export TMPDIR="$ROOT/.cache/tmp"
run_dir="$(mktemp -d "$TMPDIR/shruti-tests.XXXXXX")"
trap 'rm -rf -- "$run_dir"' EXIT
export TMPDIR="$run_dir"
(cd "$ROOT/backend" && .venv/bin/python -m pytest -q --basetemp "$TMPDIR/pytest" && .venv/bin/ruff check app tests migrations)
if [[ "${1:-}" != --backend-only ]]; then
  (cd "$ROOT/frontend" && npm run typecheck && npm test)
fi
