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

# `pip check`, with exactly one Debian 13 false positive tolerated.
#
# python3-debconf installs /usr/lib/python3/dist-packages/debconf.py with no
# .dist-info, so pip cannot see it as a distribution, while apt-listchanges
# declares `Requires-Dist: debconf`. pip therefore reports a missing dependency
# that is in fact installed and importable. It reproduces on /usr/bin/python3
# with no venv at all, so it says nothing about the mill environment.
#
# Only that single line is allowed through. Any other complaint still fails the
# script, which is the point: the check is not disabled, just made specific. The
# pattern deliberately does not pin apt-listchanges' version, so a routine
# upgrade does not resurrect the failure, and matching stays anchored to both
# ends of the line.
DEBCONF_FALSE_POSITIVE='^apt-listchanges [0-9][0-9.]* requires debconf, which is not installed\.$'
if pip_check_out="$("$VENV/bin/python" -m pip check 2>&1)"; then
    printf '%s\n' "$pip_check_out"
else
    printf '%s\n' "$pip_check_out"
    pip_check_rest="$(printf '%s\n' "$pip_check_out" | grep -Ev "$DEBCONF_FALSE_POSITIVE" | grep -v '^$' || true)"
    if [[ -n "$pip_check_rest" ]]; then
        echo "" >&2
        echo "pip check: real problems beyond the known debconf false positive:" >&2
        printf '%s\n' "$pip_check_rest" >&2
        exit 1
    fi
    echo "pip check: only the known Debian debconf false positive (python3-debconf ships no dist-info) - treating as clean." >&2
fi
"$VENV/bin/python" tools/check_mill_runtime.py "$@"
