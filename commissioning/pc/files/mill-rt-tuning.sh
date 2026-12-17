#!/bin/bash
# Real-time tuning for the mill PC: LinuxCNC uspace with a Mesa 7I95T on Ethernet.
#
# Derived from the lathe's set-cpu-performance.sh, with the machine-specific
# values collected here and the frequency pin off by default. Read and set the
# variables below before installing it.
#
#   sudo install -m 0755 mill-rt-tuning.sh /usr/local/sbin/mill-rt-tuning.sh
#   sudo install -m 0644 cpu-performance.service /etc/systemd/system/
#   sudo systemctl daemon-reload && sudo systemctl enable --now cpu-performance.service
#
# Run it by hand first and read the output: every step prints what it achieved.
# Requires these kernel arguments to have something to work with:
#   isolcpus=... irqaffinity=... intel_idle.max_cstate=2 processor.max_cstate=2

set -u

# ---------------------------------------------------------------- machine values
# Interface the Mesa card is on. Check with: ip -br link
NIC="CHANGEME"

# Cores that run the desktop and interrupts, i.e. everything NOT in isolcpus.
# These may use C1 to shed heat; isolated cores stay in POLL.
HOUSEKEEPING_CPUS="0 1"

# Frequency pin. The lathe needs one because its fanless N150 turbos to 3.6 GHz,
# reaches ~83 C and throttles continuously, and the clock swings reach the servo
# thread. An EliteDesk with a real cooler may not. Leave empty unless the throttle
# counters and latency-test on THIS machine say otherwise, then set the kHz value
# to something below the throttle point.
#   check: grep . /sys/devices/system/cpu/cpu*/thermal_throttle/*
CPU_FREQ_KHZ=""

# SCHED_FIFO priority for the Mesa receive thread: above the default IRQ thread
# priority of 50, below LinuxCNC's own real-time threads.
NAPI_PRIO=70
# -------------------------------------------------------------------------------

if [ "$NIC" = "CHANGEME" ]; then
    echo "ERROR: set NIC at the top of this script first." >&2
    exit 1
fi

if [ ! -d "/sys/class/net/$NIC" ]; then
    echo "ERROR: no interface $NIC." >&2
    exit 1
fi

# 1. Governor: lock at maximum frequency so the clock never changes under us.
for g in /sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_governor; do
    echo performance > "$g" 2>/dev/null
done
echo "governor: $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unavailable)"

# 2. Optional fixed clock, below the thermal throttle point.
# Revert by writing cpuinfo_min_freq / cpuinfo_max_freq back.
if [ -n "$CPU_FREQ_KHZ" ]; then
    for c in /sys/devices/system/cpu/cpu[0-9]*/cpufreq; do
        echo "$CPU_FREQ_KHZ" > "$c/scaling_max_freq"
        echo "$CPU_FREQ_KHZ" > "$c/scaling_min_freq"
    done
    echo "frequency pinned: $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_min_freq)-$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq) kHz"
else
    echo "frequency: not pinned (governor only)"
fi

# 3. Idle states, per core. POLL everywhere, C1 on housekeeping cores only,
# nothing deeper anywhere. Needs intel_idle.max_cstate=2 on the command line:
# max_cstate=1 exposes POLL alone, so every core spins and the package heats up.
for s in /sys/devices/system/cpu/cpu[0-9]*/cpuidle/state[0-9]*; do
    cpu=$(echo "$s" | sed -E 's|.*/cpu([0-9]+)/cpuidle/.*|\1|')
    idx=${s##*state}
    want=1
    [ "$idx" -eq 0 ] && want=0                        # POLL: always allowed
    if [ "$idx" -eq 1 ] && [[ " $HOUSEKEEPING_CPUS " == *" $cpu "* ]]; then
        want=0                                        # C1 on housekeeping cores
    fi
    echo $want > "$s/disable" 2>/dev/null
done
for c in /sys/devices/system/cpu/cpu[0-9]*; do
    [ -d "$c/cpuidle" ] || continue
    en=""
    for s in "$c"/cpuidle/state[0-9]*; do
        [ "$(cat "$s/disable")" = 0 ] && en="$en $(cat "$s/name")"
    done
    echo "idle states $(basename "$c"):$en"
done

# 4. Queueing discipline on the motion port. fq_codel is built for internet
# congestion; this is a two-node link with a 2 ms deadline.
/sbin/tc qdisc replace dev "$NIC" root pfifo_fast
echo "qdisc $NIC: $(/sbin/tc qdisc show dev "$NIC" | head -1)"

# 5. Receive path priority.
# r8169 handles its interrupt in hard-IRQ context, so packet processing runs in
# ksoftirqd at SCHED_OTHER and can be delayed past the servo period, which shows
# up as "hm2: error finishing read". Threaded NAPI moves it into a napi/<nic>
# kernel thread that can be given a real-time priority. Intel e1000e and igc
# under PREEMPT_RT usually already have a threaded IRQ named irq/NN-<nic>, which
# is raised in place. Revert: echo 0 > /sys/class/net/<nic>/threaded
echo "driver: $(/sbin/ethtool -i "$NIC" 2>/dev/null | awk -F': ' '/^driver/{print $2}')"
pids=""
if [ -w "/sys/class/net/$NIC/threaded" ]; then
    echo 1 > "/sys/class/net/$NIC/threaded"
    for _ in $(seq 20); do
        pids=$(pgrep "^napi/$NIC")
        [ -n "$pids" ] && break
        sleep 0.5
    done
else
    echo "note: /sys/class/net/$NIC/threaded not available on this kernel"
fi
# Also cover a threaded IRQ handler. comm is matched with ps because pgrep
# refuses patterns longer than 15 characters.
pids="$pids $(ps -eo pid=,comm= | awk -v n="$NIC" '$2 ~ "^irq/[0-9]+-" n "$" {print $1}')"
for p in $pids; do
    chrt -f -p "$NAPI_PRIO" "$p" 2>/dev/null && echo "RT FIFO $NAPI_PRIO: $(cat /proc/"$p"/comm) (pid $p)"
done
if [ -z "${pids// /}" ]; then
    echo "WARNING: no napi or irq thread found for $NIC."
    echo "         Packet processing stays in ksoftirqd at normal priority."
    echo "         Watch for 'hm2: error finishing read' once a config runs."
fi

exit 0
