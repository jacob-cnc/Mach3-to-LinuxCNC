# Real-time tuning

What the lathe does, why, and which parts transfer to the mill PC. The lathe's
numbers are a target to match, not values to copy blindly: three of its four
settings exist to work around hardware the EliteDesk does not have.

## What transfers

| Setting | Transfers | Note |
| --- | --- | --- |
| Isolated cores and IRQ affinity | Principle yes, values no | Depends on the core count. See below |
| Performance governor | Yes | Always correct for a machine controller |
| Shallow idle states | Yes | Same reasoning on any Intel part |
| Fixed clock frequency | Probably not | A thermal workaround for a fanless N150 |
| `pfifo_fast` on the motion port | Yes | Cheap, and `fq_codel` has no business on a point-to-point link |
| Threaded NAPI at FIFO 70 | Depends on the driver | Needed for Realtek `r8169`; check before applying. The mill's motion port is an Intel I219-LM on `e1000e`, so expect the threaded-IRQ path instead — confirm on the real-time kernel |

## 1. Boot arguments

The lathe, a four-core N150 with no hyper-threading:

    isolcpus=2,3 irqaffinity=0,1 intel_idle.max_cstate=2 processor.max_cstate=2

Read that as: cores 0 and 1 run the desktop and every interrupt, cores 2 and 3 are
reserved, and no core may enter an idle state deeper than C1.

For the EliteDesk, keep the shape and choose the core split from
`lscpu --extended`:

- Reserve two cores for LinuxCNC and leave at least two for the desktop, the GUI
  and CAM work. On a six-core part, `isolcpus=4,5 irqaffinity=0,1,2,3`. The mill
  PC's i5-6500 is four cores with no hyper-threading, so it takes the lathe's
  `isolcpus=2,3 irqaffinity=0,1` unchanged — two isolated, two for everything
  else, which is the minimum this rule allows.
- If hyper-threading is left on, isolate **both siblings** of each isolated
  physical core. `lscpu --extended` lists the sibling pairs. Isolating one thread
  of a pair while the desktop uses the other defeats the purpose.
- `intel_idle.max_cstate=2` is the value that works. `max_cstate=1` on the N150
  exposed only POLL, every core spun, and the package idled near 72 °C; expect the
  same shape of result on any Intel part.

Edit `/etc/default/grub`, run `sudo update-grub`, reboot, then compare
`/proc/cmdline` against the file. Do this every time. An edit that was never
followed by `update-grub` is indistinguishable from a working configuration until
you read `/proc/cmdline`.

`irqbalance` is not installed or running on the lathe; leave it that way, since it
would undo `irqaffinity`.

## 2. Boot-time script

[files/mill-rt-tuning.sh](files/mill-rt-tuning.sh) is the lathe's script with the
machine-specific values moved to variables at the top, and with the frequency pin
off by default. Read it, set `NIC`, `HOUSEKEEPING_CPUS` and the frequency policy
for this machine, then:

~~~sh
sudo install -m 0755 commissioning/pc/files/mill-rt-tuning.sh /usr/local/sbin/mill-rt-tuning.sh
sudo install -m 0644 commissioning/pc/files/cpu-performance.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now cpu-performance.service
systemctl status cpu-performance.service
~~~

Unlike the lathe's unit, this one runs from `/usr/local/sbin` rather than from a
working checkout, so switching branches cannot change the machine's boot-time
tuning.

What it does, in order:

1. **Performance governor** on every core. Removes clock-change latency.
2. **Frequency pin**, disabled by default. The lathe pins minimum and maximum to
   2.4 GHz because its fanless N150 otherwise throttles continuously. Enable it on
   the mill only if `latency-test` and the throttle counters say the EliteDesk has
   the same problem, and pin below the point where it throttles rather than at an
   arbitrary number.
3. **Idle states per core.** POLL everywhere, C1 on the housekeeping cores so they
   can shed heat, nothing deeper anywhere. Requires
   `intel_idle.max_cstate=2` on the command line to have states to work with.
4. **`pfifo_fast` on the motion port**, replacing `fq_codel`. The queueing
   discipline Debian defaults to is designed for internet congestion, not a
   two-node link with a 2 ms deadline.
5. **Receive path priority.** `r8169` handles its interrupt in hard-IRQ context,
   so packet processing falls to `ksoftirqd` at normal priority and can be delayed
   past the servo period, which appears as `hm2: error finishing read`. The script
   enables threaded NAPI and gives the resulting kernel thread SCHED_FIFO 70 —
   above the default IRQ thread priority of 50, below LinuxCNC's own threads.

On the mill, check which driver the motion port uses before assuming step 5 is
needed:

~~~sh
ethtool -i INTERFACE | head -2
ps -eo pid,comm,rtprio | grep -E 'irq/|napi/'
~~~

An Intel `e1000e` or `igc` port under PREEMPT_RT usually already has a threaded
IRQ named `irq/NN-INTERFACE`, which the script raises in place. A Realtek port
usually does not, and gets the threaded NAPI path instead. The script reports
which thread it found and warns if it found none.

**On the mill PC (`eno1`, `e1000e`) both exist.** The threaded IRQ
`irq/124-eno1` was already present at the default priority 50 before tuning, and
`/sys/class/net/eno1/threaded` was writable, so enabling threaded NAPI also
created `napi/eno1-8193`. The script raises both to FIFO 70 and that is what it
reported:

~~~
driver: e1000e
RT FIFO 70: napi/eno1-8193 (pid 7528)
RT FIFO 70: irq/124-eno1 (pid 893)
~~~

So the two paths are not alternatives on an Intel port under this kernel — read
"which thread it found" as possibly both. Nothing needs skipping.

## 3. Verification

After tuning, confirm each layer took effect:

~~~sh
cat /proc/cmdline
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
grep . /sys/devices/system/cpu/cpu*/cpuidle/state*/disable
tc qdisc show dev INTERFACE
ps -eo pid,comm,rtprio | grep -E 'irq/|napi/'
~~~

[files/check-pc-setup.sh](files/check-pc-setup.sh) checks all of this in one pass.

Then measure. Run `latency-test` for at least 30 minutes with the machine loaded —
window dragging, a large file copy, `glxgears`, traffic on the shop port — and
compare against the lathe:

| Measure | Lathe, qualified | Mill |
| --- | --- | --- |
| Servo thread period | 2 ms | record |
| Servo thread typical | 91 µs | record |
| Servo thread tmax | 150 µs, 7.5 % of period | record |
| Mesa read tmax | 115 µs | record |
| Write tmax | 20 µs | record |
| Motion controller tmax | 14 µs | record |
| Package temperature | 72 °C under LinuxCNC | record |
| Throttle events after boot | 0 | record |

Read the throttle counters directly rather than inferring them:

~~~sh
grep . /sys/devices/system/cpu/cpu*/thermal_throttle/* 2>/dev/null
~~~

`nohz_full` and `rcu_nocbs` were judged unnecessary on the lathe at these numbers.
Do not add them speculatively; if the mill needs them, the measurements will say
so.

## 4. How to measure without hanging the machine

Two sessions on the lathe froze the PC: once from a real-time stress test run
alongside the test suite, and once from an endless polling loop left watching HAL
pins with orphaned capture processes behind it.

- Run bounded measurements. `latency-test` and `cyclictest` with an explicit
  duration, then stop.
- Do not leave a watcher polling `halcmd` in a loop while you work.
- Kill background jobs when a measurement finishes, and check for orphans before
  starting the next one.
- Do not run real-time stress tools and the Python test suite at the same time.

## 5. Record the result

Write the final boot arguments, the script's variable values, the latency figures
and the throttle counts into the [checklist](checklist.md) and a dated
[handoff entry](../../agent-sync/HANDOFF.md). A tuned machine with no recorded
measurement cannot be distinguished later from an untuned one.
