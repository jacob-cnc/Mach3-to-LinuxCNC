#!/usr/bin/env bash
# Launch the mill GUI in an EXPLICIT mode. There is no default and no fallback.
#   ./launch_gui.sh offline          Python mock, any PC, no LinuxCNC
#   ./launch_gui.sh sim              attach to a running LinuxCNC simulation profile
#                                    ([MILL_GUI] PROFILE = sim in its INI)
#   ./launch_gui.sh live --confirm-live   real machine (not released: P6+)
set -euo pipefail
cd "$(dirname "$0")"
mode="${1:-}"
case "$mode" in
  offline|sim|live) shift ;;
  *) echo "usage: $0 offline|sim|live [--confirm-live]" >&2; exit 2 ;;
esac
PY="${PYTHON:-python3}"
[[ -x .venv/bin/python ]] && PY=.venv/bin/python
exec "$PY" -m gui.app --mode "$mode" "$@"
