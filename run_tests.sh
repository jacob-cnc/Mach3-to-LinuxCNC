#!/usr/bin/env bash
# Run the automated suite headless. No LinuxCNC, no hardware, no outputs.
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
[[ -x .venv/bin/python ]] && PY=.venv/bin/python
QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}" exec "$PY" -m pytest "$@"
