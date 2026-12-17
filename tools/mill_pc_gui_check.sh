#!/usr/bin/env bash
# Commissioning-day check of the mill GUI on the mill PC (Debian 13, LinuxCNC 2.9.10).
# Read-only towards the machine: no Mesa card, no hardware, no live config is
# touched. SIM runs headless and is stopped again. Prints PASS/FAIL per step and
# exits non-zero if any step failed. Run as the normal (non-root) user, from a
# clone of claude/mill-gui-foundation, after tools/setup_mill_venv.sh (and
# tools/setup_mill_venv.sh --test for step 3).
#   tools/mill_pc_gui_check.sh [--no-sim]
set -uo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
export PYTHONNOUSERSITE=1
# A RIP (built-from-source) LinuxCNC finds its modules only through PYTHONPATH;
# keep it for the LinuxCNC steps, clear it for the GUI's own environment.
LCNC_PYTHONPATH="${PYTHONPATH:-}"
unset PYTHONPATH QT_PLUGIN_PATH QT_QPA_PLATFORM_PLUGIN_PATH
PY="${MILL_PYTHON:-.venv-mill/bin/python}"
TPY="${MILL_TEST_PYTHON:-.venv-mill-test/bin/python}"
out="$(mktemp -d /tmp/mill-gui-check-XXXXXX)"
fails=0
step() { printf '%-44s %s\n' "$1" "$2"; [[ "$2" == PASS* || "$2" == SKIP* ]] || fails=$((fails + 1)); }

if [[ $EUID -eq 0 ]]; then echo "Run as the normal user, not root (LinuxCNC refuses root)." >&2; exit 2; fi
echo "Mill GUI check, commit $(git rev-parse --short HEAD 2>/dev/null || echo '?'), logs in $out"

# 1. Runtime: Debian 13, Python 3.13, LinuxCNC 2.9.10 bindings, pinned PyQt5/numpy/pyqtgraph.
if [[ -x "$PY" ]] && PYTHONPATH="$LCNC_PYTHONPATH" "$PY" tools/check_mill_runtime.py > "$out/runtime.txt" 2>&1; then
  step "1 runtime (check_mill_runtime)" PASS
else
  step "1 runtime (check_mill_runtime)" "FAIL (see $out/runtime.txt)"
fi

# 2. The GUI starts offline and draws every tab at the lathe screen size.
if [[ -x "$PY" ]] && QT_QPA_PLATFORM=offscreen timeout 120 "$PY" -m gui.app --mode offline \
     --inspect-sheet "$out/sheet" > "$out/offline.txt" 2>&1 \
   && [[ $(ls "$out/sheet"/*.png 2>/dev/null | wc -l) -ge 8 ]]; then
  step "2 offline GUI draws every tab" "PASS ($out/sheet)"
else
  step "2 offline GUI draws every tab" "FAIL (see $out/offline.txt)"
fi

# 3. A short offscreen test set on this PC's real Qt and fonts (screen fit, Edit,
#    Run from line, tool tags, CAM link). Full suite only at milestones.
if [[ -x "$TPY" ]]; then
  if QT_QPA_PLATFORM=offscreen timeout 600 "$TPY" -m pytest -q -p no:cacheprovider \
       tests/gui/test_main_window.py tests/gui/test_cam_link.py tests/gui/test_run_resume.py \
       tests/logic/test_tool_shape.py tests/logic/test_pattern_subroutines.py \
       tests/logic/test_drilling_cycles.py tests/logic/test_vendored_link.py \
       > "$out/tests.txt" 2>&1; then
    step "3 targeted GUI tests" "PASS ($(tail -1 "$out/tests.txt"))"
  else
    step "3 targeted GUI tests" "FAIL (see $out/tests.txt)"
  fi
else
  step "3 targeted GUI tests" "SKIP (run tools/setup_mill_venv.sh --test)"
fi

# 4. The SIM profile loads in the installed LinuxCNC and reaches E-stop, then stops.
if [[ "${1:-}" == "--no-sim" ]]; then
  step "4 SIM profile in LinuxCNC 2.9.10" "SKIP (--no-sim)"
elif ! command -v linuxcnc >/dev/null; then
  step "4 SIM profile in LinuxCNC 2.9.10" "FAIL (linuxcnc not on PATH)"
else
  export MILL_HEADLESS=1 MILL_HEADLESS_STOP="$out/stop"
  probe() { PYTHONPATH="$LCNC_PYTHONPATH" python3 -c \
      "import linuxcnc;s=linuxcnc.stat();s.poll();print(s.task_state)" 2>/dev/null; }
  (cd config/sim && PYTHONPATH="$LCNC_PYTHONPATH" linuxcnc industry-mill-sim.ini \
      > "$out/sim.txt" 2>&1) &
  state=""
  for _ in $(seq 1 40); do
    sleep 1
    state=$(probe) && break
  done
  sleep 2
  state=$(probe || echo none)
  touch "$out/stop"; wait || true
  for f in "$HOME/linuxcnc_print.txt" "$HOME/linuxcnc_debug.txt"; do
    [[ -f "$f" ]] && cp "$f" "$out/"
  done
  if [[ "$state" == "1" ]]; then step "4 SIM profile in LinuxCNC 2.9.10" PASS
  else step "4 SIM profile in LinuxCNC 2.9.10" "FAIL (task_state=$state, see $out/sim.txt and linuxcnc_*.txt)"; fi
fi

echo
if (( fails )); then echo "$fails step(s) failed."; exit 1; fi
echo "All steps passed. Next: launch the GUI on the screen (tools/install_mill_launchers.sh)."
