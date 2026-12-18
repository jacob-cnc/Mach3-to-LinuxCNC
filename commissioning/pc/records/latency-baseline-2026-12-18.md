# Latency baseline — 2026-12-18, before the real-time kernel

The checklist asks for a baseline `latency-test` before tuning. `latency-test`
ships with LinuxCNC, which is not installed yet, so this baseline is
`cyclictest` from `rt-tests` instead. It measures the same thing — how late a
periodic real-time thread is woken — without needing LinuxCNC's HAL.

## Conditions

| Item | Value |
| --- | --- |
| Kernel | `6.12.122+deb13-amd64` — Debian's **stock** kernel, not PREEMPT_RT |
| BIOS | N21 02.63 with the seven commissioning changes applied and verified |
| Boot arguments | `ro quiet` only. **No** `isolcpus`, `irqaffinity` or `intel_idle.max_cstate` |
| Governor | `powersave` (stock); the tuning service is not installed |
| Load | Idle Xfce desktop. **Not** a loaded test |
| Command | `cyclictest -S -p 80 -i 200 -D 5m -m -q` |

## Result

| Thread | CPU | Cycles | Min | Avg | **Max** |
| --- | --- | --- | --- | --- | --- |
| T0 | 0 | 1 499 892 | 2 µs | 2 µs | **260 µs** |
| T1 | 1 | 428 569 | 2 µs | 2 µs | **221 µs** |
| T2 | 2 | 249 996 | 2 µs | 2 µs | **210 µs** |
| T3 | 3 | 176 467 | 2 µs | 2 µs | **152 µs** |

**Worst case 260 µs, average 2 µs on every core.**

## Reading it

The average is already excellent and tells us nothing useful — on a stock kernel
the average was never the problem. The 260 µs maximum is the number that
matters, and at a 2 ms servo period it is 13 % of the period, against the
lathe's qualified 150 µs at 7.5 %. That is the gap the real-time kernel and the
boot arguments have to close.

Two caveats that keep this honest, and that stop it being quoted later as
better than it is:

1. **`-m` locks memory, but `cyclictest` also opens `/dev/cpu_dma_latency` and
   writes 0 for the duration** — the line `# /dev/cpu_dma_latency set to 0us` in
   the output. That pins the package to C0 while the test runs, which is part of
   what `intel_idle.max_cstate=2` and the tuning script are for. So this
   baseline already has one of the tunings silently applied. The untuned machine
   under a real workload is **worse** than 260 µs, not better.
2. **This was idle.** `rt-tuning.md` asks for the measurement under load —
   window dragging, a large file copy, `glxgears`, traffic on the shop port. An
   idle baseline is a floor, not a figure to compare against the lathe's loaded
   result.

Neither caveat is worth fixing by re-running on this kernel. The point of the
baseline is to have a before-number on record, and the comparison that decides
anything is the loaded `latency-test` on the real-time kernel, after tuning,
which `rt-tuning.md` section 3 specifies.

## Also recorded

Thermal throttle counters after this run, read from
`/sys/devices/system/cpu/cpu*/thermal_throttle/*`: see
[throttle-2026-12-18.txt](throttle-2026-12-18.txt). The lathe's figure is 0.
