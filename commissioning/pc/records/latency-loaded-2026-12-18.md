# Loaded latency, after real-time tuning — 2026-12-18

Run on MillingMachine (EliteDesk 800 G2 DM, i5-6500) on the PREEMPT_RT kernel
with the tuning from [rt-tuning.md](../rt-tuning.md) applied. This is the
"after" figure the install guide's step 10 asks for. The "before" figure is
[latency-baseline-2026-12-18.md](latency-baseline-2026-12-18.md).

Sampled series: [latency-loaded-2026-12-18.csv](latency-loaded-2026-12-18.csv).
Throttle counters read straight afterwards:
[throttle-after-loaded-2026-12-18.txt](throttle-after-loaded-2026-12-18.txt).

## Result

| Measure | Lathe, qualified | **Mill, this run** |
| --- | --- | --- |
| Servo thread period | 2 ms | **2 ms** |
| Servo thread tmax | 150 µs, 7.5 % of period | **49.7 µs, 2.48 % of period** |
| Servo thread typical | 91 µs | **not captured — see below** |
| Package temperature under load | 72 °C | **67 °C max (56 °C at start)** |
| Throttle events during the run | 0 | **0, core and package, all four cores** |

Duration 31 min 36 s of sampling (1896 s), 64 samples at 30 s intervals, on top
of a 15 s settle before the load started. Load average averaged 7.84 and peaked
at 8.70.

**The maximum was reached at 151 s and did not move for the remaining 29
minutes.** That matters more than the figure itself: the guide's concern is
occasional spikes of hundreds of microseconds from firmware stealing the CPU,
and a ceiling that is hit early and then stays flat for half an hour is the
signature of a machine that does not do that.

## How it was measured

`latency-test 2ms`, single servo thread at the lathe's 2 ms period so the
numbers are comparable. Jitter was read from the running HAL instance with
`halcmd gets sj` every 30 s, since the figure needed to be captured without a
person watching the Tk window.

Load applied for the whole run, per the guide's "load the machine":

- four CPU hogs (`sha256sum /dev/zero`), which land on the housekeeping cores
  because 2 and 3 are isolated
- two `glxgears` instances, for GPU and X server load
- continuous 1.5 GB direct-I/O write-then-read loop on the NVMe
- a loopback TCP stream, to keep the network stack and softirqs busy

**Two honest gaps in this run:**

1. **No traffic on the motion port.** `eno1` has no cable until the 7I95T is
   connected, so the one load that matters most for `hm2: error finishing read`
   could not be applied. This figure does not prove the receive path; it proves
   the CPU and kernel. Re-measure once the card is cabled.
2. **"Typical" was not captured.** The `sj` signal is a *cumulative maximum*, so
   sampling it gives tmax and nothing else. The lathe's 91 µs typical has no
   counterpart here. Read it off the `latency-test` window or use
   `latency-histogram` if the comparison is wanted.

`latency-test` also printed `iopl() failed: Operation not permitted` and
`cannot gain I/O privileges ... parallel port access is not allowed`. That is
Secure Boot, which is enabled and staying enabled, refusing direct port I/O. It
is irrelevant to this machine — the mill drives a Mesa 7I95T over Ethernet and
uses no parallel port — but it would matter on a parport machine, and it is
noted here so nobody has to rediscover it.

## Turbo and the frequency pin

**Turbo stays on. No frequency pin.**

The lathe pins its clock because a fanless N150 turbos to 3.6 GHz, reaches about
83 °C and throttles continuously, and those clock swings reach the servo thread.
The EliteDesk does not have that problem and the counters say so directly: 31
minutes at a load average near 8 produced **zero throttle events**, core or
package, on all four cores, and the package settled at 67 °C — five degrees
below what the lathe reaches under LinuxCNC.

So `CPU_FREQ_KHZ` stays empty in
[files/mill-rt-tuning.sh](../files/mill-rt-tuning.sh), the governor does the work
alone, and the BIOS turbo setting stays enabled. This is the latency result that
Jacob said should decide it, rather than copying the lathe.

One caveat worth keeping: this ran with an 18.5-inch temporary monitor and no
Mesa card, in whatever ambient the shop was at overnight. Cabinet temperature
with the real panel and the card powered is the condition that could still
change the answer, so re-read the throttle counters after the first real
configuration runs.
