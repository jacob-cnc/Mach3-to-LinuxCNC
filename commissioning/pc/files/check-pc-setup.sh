#!/bin/bash
# Read-only check of a LinuxCNC controller PC against this project's targets.
#
# Changes nothing: no package, service, file or interface is touched, and root is
# not required. Targets Debian 13 trixie, Python 3.13 and LinuxCNC 2.9.10. It is
# safe to run on the lathe, but until the lathe is upgraded it reports FAIL for
# the platform, LinuxCNC and interpreter items because it still runs Debian 12.
#
#   commissioning/pc/files/check-pc-setup.sh
#   MESA_NIC=enp1s0 commissioning/pc/files/check-pc-setup.sh
#
# Exits 1 if anything required is missing. WARN items need a judgement, not a fix.
# The authority for the Python environment is tools/check_mill_runtime.py; this
# script covers the system underneath it.

LC_ALL=C
pass=0; warn=0; fail=0
p() { printf 'PASS  %-34s %s\n' "$1" "$2"; pass=$((pass+1)); }
w() { printf 'WARN  %-34s %s\n' "$1" "$2"; warn=$((warn+1)); }
f() { printf 'FAIL  %-34s %s\n' "$1" "$2"; fail=$((fail+1)); }
i() { printf 'INFO  %-34s %s\n' "$1" "$2"; }
hdr() { printf '\n== %s\n' "$1"; }

ver() { dpkg-query -W -f='${Version}' "$1" 2>/dev/null; }
status() { dpkg-query -W -f='${Status}' "$1" 2>/dev/null; }

hdr "Platform"
. /etc/os-release 2>/dev/null
if [ "${ID:-}" = debian ] && [ "${VERSION_CODENAME:-}" = trixie ]; then
    p "Debian 13 trixie" "${PRETTY_NAME} $(cat /etc/debian_version 2>/dev/null)"
else
    f "Debian 13 trixie" "found ${PRETTY_NAME:-unknown}"
fi
i "hostname" "$(hostname)"

k=$(uname -r)
if uname -a | grep -q PREEMPT_RT && [[ "$k" == *rt-amd64 ]]; then
    p "real-time kernel" "$k"
else
    f "real-time kernel" "$k is not a PREEMPT_RT rt-amd64 kernel"
fi
if [ -n "$(ver linux-image-rt-amd64)" ]; then
    p "linux-image-rt-amd64" "$(ver linux-image-rt-amd64)"
else
    w "linux-image-rt-amd64" "metapackage absent: this kernel will never be updated"
fi

hdr "Boot arguments"
cmd=$(cat /proc/cmdline)
for tok in isolcpus= irqaffinity= intel_idle.max_cstate=2 processor.max_cstate=2; do
    if grep -q -- "$tok" <<<"$cmd"; then
        p "cmdline $tok" "$(tr ' ' '\n' <<<"$cmd" | grep -- "$tok" | tr '\n' ' ')"
    else
        w "cmdline $tok" "absent"
    fi
done
if [ -r /etc/default/grub ]; then
    miss=""
    for tok in $(sed -n 's/^GRUB_CMDLINE_LINUX_DEFAULT="\(.*\)"/\1/p' /etc/default/grub); do
        [ "$tok" = quiet ] && continue
        grep -q -- "$tok" <<<"$cmd" || miss="$miss $tok"
    done
    if [ -z "$miss" ]; then
        p "grub matches /proc/cmdline" "no pending update-grub"
    else
        f "grub matches /proc/cmdline" "in grub but not running:$miss"
    fi
fi
if pgrep -x irqbalance >/dev/null 2>&1; then
    f "irqbalance not running" "running: it will undo irqaffinity"
else
    p "irqbalance not running" "absent"
fi

hdr "LinuxCNC"
st=$(status linuxcnc-uspace); v=$(ver linuxcnc-uspace)
LCV=1:2.9.10
if [ "$st" = "install ok installed" ] && [ "$v" = "$LCV" ]; then
    p "linuxcnc-uspace" "$v, $st"
elif [ -z "$v" ]; then
    f "linuxcnc-uspace" "not installed"
else
    f "linuxcnc-uspace" "want $LCV install ok installed, got '$v' '$st'"
fi
v=$(ver linuxcnc-uspace-dev)
[ "$v" = "$LCV" ] && p "linuxcnc-uspace-dev" "$v" || w "linuxcnc-uspace-dev" "${v:-absent}, halcompile needs it"
if grep -rqs "Pin: version $LCV\$" /etc/apt/preferences.d/ 2>/dev/null; then
    p "apt pin on ${LCV#1:}" "present"
else
    w "apt pin on ${LCV#1:}" "absent: apt can install another 2.9 release"
fi
if ls /etc/apt/keyrings/linuxcnc-archive-2025.gpg >/dev/null 2>&1 &&
   gpg --show-keys --with-colons /etc/apt/keyrings/linuxcnc-archive-2025.gpg 2>/dev/null |
       grep -q '^fpr:.*0CE3E44425B11F871BBCC6F5E43B5A8E78CC2927'; then
    p "LinuxCNC signing key" "0CE3E444...78CC2927 in /etc/apt/keyrings"
else
    w "LinuxCNC signing key" "2025 key not found at /etc/apt/keyrings/linuxcnc-archive-2025.gpg"
fi
[ -n "$(ver mesaflash)" ] && p "mesaflash" "$(ver mesaflash)" || w "mesaflash" "absent"

hdr "Python and Qt"
first=$(command -v python3)
[ "$first" = /usr/bin/python3 ] && p "python3 on PATH" "$first" \
    || w "python3 on PATH" "$first resolves first, not /usr/bin/python3"
pv=$(/usr/bin/python3 -V 2>&1 | awk '{print $2}')
case "$pv" in 3.13.*) p "interpreter" "$pv" ;; *) f "interpreter" "want 3.13.x, got $pv" ;; esac
if out=$(/usr/bin/python3 -c 'import linuxcnc,hal;print(linuxcnc.__file__)' 2>&1); then
    case "$out" in
        /usr/lib/python3/dist-packages/*) p "linuxcnc and hal bindings" "$out" ;;
        *) w "linuxcnc and hal bindings" "imported from $out" ;;
    esac
else
    f "linuxcnc and hal bindings" "import failed"
fi
qv=$(ver python3-pyqt5)
case "$qv" in 5.15.*) p "python3-pyqt5" "$qv" ;; *) f "python3-pyqt5" "want Debian 5.15.x, got ${qv:-absent}" ;; esac
for fp in fonts-jetbrains-mono fonts-inter; do
    v=$(ver "$fp"); [ -n "$v" ] && p "$fp" "$v" || f "$fp" "absent: GUI layout depends on it"
done
ul=$(ls -d "$HOME"/.local/lib/python3.*/site-packages 2>/dev/null | head -1)
if [ -n "$ul" ] && [ -n "$(ls -A "$ul" 2>/dev/null)" ]; then
    w "no user site packages" "$(ls "$ul" | wc -l) entries in $ul"
else
    p "no user site packages" "clean"
fi
case "$(command -v conda || true)$(ls -d "$HOME"/miniforge3 "$HOME"/miniconda3 "$HOME"/anaconda3 2>/dev/null)" in
    "") p "no conda or miniforge" "clean" ;;
    *)  w "no conda or miniforge" "present: it shadows /usr/bin/python3 on PATH" ;;
esac
req=runtime/requirements-mill.txt
want_np=$(sed -n 's/^numpy==//p' "$req" 2>/dev/null)
want_pg=$(sed -n 's/^pyqtgraph==//p' "$req" 2>/dev/null)
for venv in .venv-mill .venv-mill-test; do
    if [ -x "$venv/bin/python" ]; then
        out=$(PYTHONNOUSERSITE=1 "$venv/bin/python" -I -c 'import numpy,pyqtgraph;print(numpy.__version__,pyqtgraph.__version__)' 2>&1)
        [ -n "$want_np" ] && [ "$out" = "$want_np $want_pg" ] && p "$venv" "numpy/pyqtgraph $out" || w "$venv" "$out, want ${want_np:-?} ${want_pg:-?} from $req"
    else
        i "$venv" "not built here; run tools/setup_mill_venv.sh from the repository root"
    fi
done

hdr "Real-time tuning"
govs=$(cat /sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_governor 2>/dev/null | sort -u | tr '\n' ' ')
[ "$govs" = "performance " ] && p "governor" "performance on all cores" \
    || w "governor" "${govs:-unreadable}"
deep=""
for s in /sys/devices/system/cpu/cpu[0-9]*/cpuidle/state[0-9]*; do
    [ -r "$s/disable" ] || continue
    [ "$(cat "$s/disable")" = 0 ] || continue
    n=$(cat "$s/name")
    case "$n" in POLL|C1|C1E) ;; *) deep="$deep $(basename "$(dirname "$(dirname "$s")")"):$n" ;; esac
done
[ -z "$deep" ] && p "idle states" "nothing deeper than C1 enabled" \
    || w "idle states" "enabled:$deep"
thr=$(cat /sys/devices/system/cpu/cpu[0-9]*/thermal_throttle/*_throttle_count 2>/dev/null | paste -sd+ | bc 2>/dev/null)
[ -n "$thr" ] && { [ "$thr" = 0 ] && p "throttle events" "0 since boot" || w "throttle events" "$thr since boot"; }
systemctl is-enabled cpu-performance.service >/dev/null 2>&1 \
    && p "tuning service" "enabled, $(systemctl is-active cpu-performance.service)" \
    || w "tuning service" "cpu-performance.service not enabled"

hdr "Network"
nic="${MESA_NIC:-}"
if [ -z "$nic" ]; then
    nic=$(ip -o -4 addr show 2>/dev/null | awk '$4 ~ /^192\.168\.1\./ {print $2; exit}')
fi
if [ -z "$nic" ]; then
    w "motion interface" "no interface on 192.168.1.0/24; set MESA_NIC= to check one"
else
    p "motion interface" "$nic $(ip -o -4 addr show dev "$nic" | awk '{print $4}')"
    i "driver" "$(/sbin/ethtool -i "$nic" 2>/dev/null | awk -F': ' '/^driver/{print $2}')"
    q=$(/sbin/tc qdisc show dev "$nic" 2>/dev/null | head -1 | awk '{print $2}')
    [ "$q" = pfifo_fast ] && p "qdisc on $nic" "$q" || w "qdisc on $nic" "${q:-unknown}, want pfifo_fast"
    rt=$(ps -eo comm=,rtprio= | awk -v n="$nic" '$1 ~ ("napi/" n) || $1 ~ ("^irq/[0-9]+-" n "$") {print $1" FIFO "$2}')
    [ -n "$rt" ] && p "receive thread priority" "$rt" \
        || w "receive thread priority" "no napi or irq thread for $nic at real-time priority"
    gw=$(ip -4 route show dev "$nic" 2>/dev/null | grep -c '^default')
    [ "$gw" = 0 ] && p "no gateway on $nic" "point-to-point" || w "no gateway on $nic" "default route present"
fi

hdr "Hygiene"
[ -z "$(ver unattended-upgrades)" ] && p "unattended-upgrades absent" "clean" \
    || w "unattended-upgrades absent" "installed: updates should be deliberate"
free_gb=$(df -BG --output=avail / 2>/dev/null | tail -1 | tr -dc '0-9')
[ "${free_gb:-0}" -ge 10 ] && p "free space on /" "${free_gb} GB" || f "free space on /" "${free_gb} GB"
drm=$(ls /sys/class/drm 2>/dev/null | grep -c '^card')
[ "$drm" -gt 0 ] && p "graphics driver bound" "$drm drm node(s)" \
    || w "graphics driver bound" "no drm connectors: framebuffer only, no monitor hot-plug"
[ -n "$(ver solaar)" ] && p "solaar" "$(ver solaar)" || i "solaar" "absent; needed for Logitech receivers"

printf '\n%s\n' "----------------------------------------------------------------"
printf 'PASS %d   WARN %d   FAIL %d\n' "$pass" "$warn" "$fail"
[ "$fail" -gt 0 ] && exit 1
exit 0
