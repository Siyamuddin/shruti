#!/usr/bin/env bash
source "$(dirname -- "${BASH_SOURCE[0]}")/_runtime.sh"
export PYTHONPATH="$ROOT/backend${PYTHONPATH:+:$PYTHONPATH}"
cd "$original_pwd"
exec "$PYTHON" -m app.cli import-demo "$@"
