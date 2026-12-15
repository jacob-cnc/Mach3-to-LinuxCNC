#!/usr/bin/env bash
# Launch the mill GUI in an EXPLICIT mode. There is no default and no fallback.
#   ./launch_gui.sh offline               Python mock, no LinuxCNC
#   ./launch_gui.sh sim                   attach to a running LinuxCNC simulation profile
#                                         ([MILL_GUI] PROFILE = sim in its INI)
#   ./launch_gui.sh live --confirm-live   real machine (not released: P6+)
# Runs the isolated mill interpreter (.venv-mill, see tools/setup_mill_venv.sh) with
# user site packages disabled and inherited Python/Qt overrides cleared, so the
# lathe's environment can neither leak in nor be changed (runtime/README.md).
set -euo pipefail
cd "$(dirname "$0")"
mode="${1:-}"
case "$mode" in
  offline|sim|live) shift ;;
  *) echo "usage: $0 offline|sim|live [--confirm-live]" >&2; exit 2 ;;
esac
PY="${MILL_PYTHON:-.venv-mill/bin/python}"
if [[ ! -x "$PY" ]]; then
  echo "Mill environment missing: run tools/setup_mill_venv.sh (or set MILL_PYTHON)" >&2
  exit 2
fi
export PYTHONNOUSERSITE=1
unset PYTHONPATH QT_PLUGIN_PATH QT_QPA_PLATFORM_PLUGIN_PATH
exec "$PY" -m gui.app --mode "$mode" "$@"
