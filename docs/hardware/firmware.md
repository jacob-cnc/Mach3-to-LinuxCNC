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
| StepGen 3–4 | TB3 20–23 and TB4 2–5 | Two spare routed channels |
| PWM0 / direction | TB4 8/9 and 10/11 | SPINX1A. Enable still needs separate O00 |
| SSerial module 0, channel 0 | TB4 14/15 RX, 16/17 TX | Proposed 7I73 |
| Same module, channel 1 | TB4 20/21 RX, 22/23 TX | Unallocated |

## Offline routing comparison

Run `python -B tools/firmware_review.py` from the repository root. It checks the supplied candidate pin and binary SHA-256 digests and derives 14 routes for comparison with the [I/O register](io-register.md). These cover M01–M06, S01–S02 and O00–O05, including both unused outputs. The pin report lists six StepGen instances. Only five have complete external step and direction pairs. Three are assigned, leaving two routed spares.

For a saved report in the same text layout, append `--report PATH_TO_SAVED_PIN_REPORT`. The comparison requires the MESA7I95 board label, matching module counts and all 58 indexed I/O assignments, including both Smart Serial channels. It makes no connection to a board. Preserve the original capture if the reporting tool uses a different layout. A format rejection needs manual review.

The supplied 7i95t_d.pin failed comparison. I/O 10 and 11 route StepGen 5 where the candidate has PWM and direction. The comparison does not establish the installed bitstream, clock or register configuration, individual multiplexed field input wiring, 7I73 discovery or electrical compatibility. The candidate report compared with itself is a test control only.

**Disposition:** Candidate passes the routing review. The pin report cannot prove installed firmware, electrical margins or live enumeration. For the next bench review use the [LinuxCNC MesaFlash project](https://github.com/LinuxCNC/mesaflash) to identify the board and capture a read-only HostMot2 report with the supported device name, actual address and --readhmid. Compare pin functions above, then verify Smart Serial discovery and panel data separately. No write, reload or flash is part of the survey.
