#!/usr/bin/env bash
source "$(dirname -- "${BASH_SOURCE[0]}")/_runtime.sh"
exec "$PYTHON" -m app.cli refresh "$@"
