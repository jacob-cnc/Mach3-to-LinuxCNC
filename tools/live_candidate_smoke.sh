#!/usr/bin/env bash
# Load the LIVE CANDIDATE profile (config/live) in real LinuxCNC with a stand-in
# for the Mesa board, check it reaches E-stop with the panel logic bound, stop.
# Never touches hardware: hm2 is not loaded. Needs LinuxCNC's rip-environment
# sourced and a non-root user. Usage: tools/live_candidate_smoke.sh
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
run="$(mktemp -d /tmp/mill-live-smoke-XXXXXX)"
mkdir -p "$run/config"
cp -r "$root/config/sim" "$root/config/live" "$run/config/"
live="$run/config/live"
cp "$root/tools/live_smoke/fake_hm2.py" "$live/"
cp "$live/hm2-7i95t.hal" "$live/hm2-7i95t.hal.orig"
sed -i -e '/^loadrt hostmot2$/d' \
       -e 's|^loadrt \[HM2\]DRIVER.*|loadusr -Wn hm2_7i95t.0 python3 fake_hm2.py hm2-7i95t.hal.orig|' \
       -e '/^addf hm2_7i95t\.0\.\(read\|write\)/d' "$live/hm2-7i95t.hal"
sed -i 's|^DISPLAY = dummy|DISPLAY = ../sim/display.sh|' "$live/industry-mill-live.ini"
# Fill only the disposable no-driver copy. Never permit motion.
grep -q '^loadusr -Wn hm2_7i95t.0 python3 fake_hm2.py' "$live/hm2-7i95t.hal"
if grep -Eq '^loadrt (hostmot2|hm2_eth|\[HM2\])' "$live/hm2-7i95t.hal"; then exit 1; fi
sed -i -e 's/^ENCODER_SCALE = TBD$/ENCODER_SCALE = 5080/' \
       -e 's/^\(P\|I\|D\|FF1\|DEADBAND\|MAX_OUTPUT\|MAX_ERROR\) = TBD$/\1 = 0/' "$live/industry-mill-live.ini"
export MILL_HEADLESS=1 MILL_HEADLESS_STOP="$run/stop"
(cd "$live" && linuxcnc industry-mill-live.ini > "$run/linuxcnc.log" 2>&1) &
for _ in $(seq 1 40); do sleep 1; halcmd show sig mill-start-request >/dev/null 2>&1 && break; done
sleep 3
state=$(python3 -c "import linuxcnc;s=linuxcnc.stat();s.poll();print(s.task_state)")
touch "$run/stop"; wait || true
if [[ "$state" == "1" ]]; then echo "OK: live candidate loaded, task in E-stop ($run)"; exit 0; fi
echo "FAIL: task_state=$state, see $run/linuxcnc.log" >&2; exit 1
