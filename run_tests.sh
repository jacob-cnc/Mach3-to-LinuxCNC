#!/usr/bin/env bash
# Run the automated suite headless in the disposable mill test environment.
# No LinuxCNC, no hardware, no outputs.
set -euo pipefail
cd "$(dirname "$0")"
PY="${MILL_PYTHON:-.venv-mill-test/bin/python}"
if [[ ! -x "$PY" ]]; then
  echo "Test environment missing: run tools/setup_mill_venv.sh --test (or set MILL_PYTHON)" >&2
  exit 2
fi
export PYTHONNOUSERSITE=1
unset PYTHONPATH QT_PLUGIN_PATH QT_QPA_PLATFORM_PLUGIN_PATH
QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}" exec "$PY" -m pytest "$@"
