#!/usr/bin/env bash
# Run the SIM integration tests: start LinuxCNC headless with config/sim,
# drive the panel signals with halcmd and check LiveBackend end to end.
#
# Needs LinuxCNC 2.9 (package install, or a run-in-place build with
# scripts/rip-environment sourced first) and a normal user: LinuxCNC refuses
# to run as root. Simulation only: config/sim loops motion back in software.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${MILL_PYTHON:-.venv-mill-test/bin/python}"
if [[ ! -x "$PY" ]]; then
  echo "Test environment missing: run tools/setup_mill_venv.sh --test (or set MILL_PYTHON)" >&2
  exit 2
fi
if ! command -v linuxcnc >/dev/null; then
  echo "linuxcnc not on PATH (install LinuxCNC 2.9 or source scripts/rip-environment)" >&2
  exit 2
fi
if pgrep -x milltask >/dev/null; then
  echo "A LinuxCNC session is already running; stop it first" >&2
  exit 2
fi
export PYTHONNOUSERSITE=1
# A run-in-place build provides the linuxcnc/hal modules through PYTHONPATH.
if [[ -z "${EMC2_HOME:-}" ]]; then unset PYTHONPATH; fi
unset QT_PLUGIN_PATH QT_QPA_PLATFORM_PLUGIN_PATH
# One pytest process per file: each file's `sim` fixture starts its own
# LinuxCNC, and a process that already attached to an earlier session keeps
# reading that session's tool data (tool edits never show up: test_13/24/27
# failed whenever another SIM file ran first in the same process).
status=0
for file in tests/sim/test_*.py; do
  rc=0
  "$PY" -m pytest "$file" -v -p no:cacheprovider "$@" || rc=$?
  # 5 = nothing selected in this file by -k: not a failure.
  if [[ $rc -ne 0 && $rc -ne 5 ]]; then status=$rc; fi
done
exit $status
