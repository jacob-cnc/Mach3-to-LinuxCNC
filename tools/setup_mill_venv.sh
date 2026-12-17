#!/usr/bin/env bash
# Create the isolated mill environments described in runtime/README.md.
#   tools/setup_mill_venv.sh          -> .venv-mill       (runtime)
#   tools/setup_mill_venv.sh --test   -> .venv-mill-test  (disposable test env)
# Uses Debian /usr/bin/python3 with system site packages visible (PyQt5, linuxcnc,
# hal come from Debian/LinuxCNC). Never touches the lathe, user site or global pips.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=/usr/bin/python3
if [[ $# -gt 1 || ( $# -eq 1 && "${1:-}" != "--test" ) ]]; then
    echo "Usage: $0 [--test]" >&2
    exit 2
fi
if (( $# )); then
    VENV=.venv-mill-test
    REQ=runtime/requirements-test.txt
else
    VENV=.venv-mill
    REQ=runtime/requirements-mill.txt
fi
export PYTHONNOUSERSITE=1
unset PYTHONPATH QT_PLUGIN_PATH QT_QPA_PLATFORM_PLUGIN_PATH
[[ -x "$VENV/bin/python" ]] || "$PY" -m venv --system-site-packages "$VENV"
"$VENV/bin/python" -m pip install -r "$REQ"
"$VENV/bin/python" -m pip check
"$VENV/bin/python" tools/check_mill_runtime.py "$@"
