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
# pip check, minus one known Debian 13 false positive: python3-debconf ships no
# dist-info, so pip cannot see it, while apt-listchanges declares
# Requires-Dist: debconf (found on the mill PC, 2026-12-18; reproduces on
# /usr/bin/python3). That exact line is ignored only while debconf.py really
# imports; any other pip check complaint still fails the setup.
KNOWN_FALSE="apt-listchanges 4.8 requires debconf, which is not installed."
if ! out=$("$VENV/bin/python" -m pip check 2>&1); then
    rest=$(printf '%s\n' "$out" | grep -vxF "$KNOWN_FALSE" || true)
    if [[ -n "$rest" ]] || ! "$VENV/bin/python" -c "import debconf" 2>/dev/null; then
        printf '%s\n' "$out" >&2
        exit 1
    fi
    echo "pip check: ignoring the known Debian 13 debconf metadata false positive"
fi
"$VENV/bin/python" tools/check_mill_runtime.py "$@"
