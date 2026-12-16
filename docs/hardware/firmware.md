# 7I95T firmware evidence

[Local firmware, pin reports and manufacturer manuals](../../reference/README.md)

Reviewed the owner-supplied 7i95t.zip on 2026-12-14. Only the archive was inspected. No controller was contacted. These SHA-256 values identify the supplied files, without authenticating their origin.

| File | SHA-256 |
| --- | --- |
| 7i95t.zip | 438dadf62d3b86dea758722b3d4c0927cfcf4a20474823a1ac396cf7cf39c6c7 |
| 7i95t_1pwmd.pin | 5f28b4159a0a10b42dd287d61425c32b9fc6765b4503ab86b517472bf0d2cff8 |
| 7i95t_1pwmd.bin | 0bb785ef9435f9fcfeb309228bdacd4663e9c23e0d9fbe5c158568813fd06db1 |

Both files are under 7i95t/configs/hostmot2/. The supplied pin report supports the following simultaneous functions.

| Resource | Pin report | Use |
| --- | --- | --- |
| StepGen 0–2 | TB3 2–5, 8–11, 14–17 | Proposed XYZ |
| MuxedQCount 0–2 | TB1, shared FPGA I/O 18/19 and 21/22 for A/B, selector 27 | [E04B XYZ scales](linear-scales.md). Channels 3–5 remain spare on TB2. |
| StepGen 3–4 | TB3 20–23 and TB4 2–5 | Two spare routed channels |
| PWM0 / direction | TB4 8/9 and 10/11 | SPINX1A. Enable still needs separate O00 |
| SSerial module 0, channel 0 | TB4 14/15 RX, 16/17 TX | Proposed 7I73 |
| Same module, channel 1 | TB4 20/21 RX, 22/23 TX | Unallocated |

## Offline routing comparison

The E04B check compares all 12 proposed DE9 paths with the [manual-based TB1 schedule](linear-scales.md) and checks the assigned A/B groups and mux selector in the candidate report. X and Y share the first multiplexer group. Z shares the second with the first spare on TB2. The group number is not the LinuxCNC channel number. Power assignments come from the manual. No index is assigned.

### P2.3 · XYZ demand with position correction

The [review INI at 6440b13](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/6440b13/config/live/industry-mill-live.ini) requests three step generators, three encoder channels and one PWM generator. These figures use the unverified example of 8,128 pulses/in and the 1 ms servo period. Compare the generator ceiling as well as commanded feed because feedback correction can request extra speed.

| Axis | Planned speed (in/s) | Pulses/s at planned speed | Pulses/s at generator cap | Counts/s at planned speed, 5,080 or 20,320 counts/in |
| --- | ---: | ---: | ---: | ---: |
| X | 0.65 | 5,283.2 | 6,502.4 | 3,302 or 13,208 |
| Y | 0.65 | 5,283.2 | 6,502.4 | 3,302 or 13,208 |
| Z | 0.40 | 3,251.2 | 6,502.4 | 2,032 or 8,128 |

Each generator has a draft cap of 0.80 in/s. The difference from planned speed is 0.15 in/s on X and Y and 0.40 in/s on Z. At that cap, equivalent scale travel gives 4,064 or 16,256 counts/s per moving axis, averaging 4.064 or 16.256 counts per servo period. The counters accumulate between reads. A GUI sample cannot establish servo timing.

The [2.9.6 step generator](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/hal/drivers/mesa-hostmot2/stepgen.c#L245-L290) limits velocity using pulse timing and step scale. The draft 5,000 ns high plus 5,000 ns low gives an ideal 100,000 pulses/s per channel. Compare per channel rather than summing three independent generators. The installed drive input ceiling, timing quantization, direction changes, loaded servo latency and permitted PID output remain unverified. Recalculate with [F03/F04 and F09](survey.md) before choosing limits. Neither the spare speed nor the timing ratio establishes available motor torque or tracking performance.

### Saved report comparison

Run `python -B tools/firmware_review.py` from the repository root. It checks the supplied candidate pin and binary SHA-256 digests and derives 14 routes for comparison with the [I/O register](io-register.md). These cover M01–M06, S01–S02 and O00–O05, including both unused outputs. The pin report lists six StepGen instances. Only five have complete external step and direction pairs. Three are assigned, leaving two routed spares.

For a saved report in the same text layout, append `--report PATH_TO_SAVED_PIN_REPORT`. The comparison requires the MESA7I95 board label, matching module counts and all 58 indexed I/O assignments, including both Smart Serial channels. It makes no connection to a board. Preserve the original capture if the reporting tool uses a different layout. A format rejection needs manual review.

The supplied 7i95t_d.pin failed comparison. I/O 10 and 11 route StepGen 5 where the candidate has PWM and direction. The comparison does not establish the installed bitstream, clock or register configuration, individual multiplexed field input wiring, 7I73 discovery or electrical compatibility. The candidate report compared with itself is a test control only.

**Disposition:** Candidate passes the routing review. The pin report cannot prove installed firmware, electrical margins or live enumeration. For the next bench review use the [LinuxCNC MesaFlash project](https://github.com/LinuxCNC/mesaflash) to identify the board and capture a read-only HostMot2 report with the supported device name, actual address and --readhmid. Compare pin functions above, then verify Smart Serial discovery and panel data separately. No write, reload or flash is part of the survey.
