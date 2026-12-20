# Live HAL/INI review against Review K

Status: desk review, 2026-12-20, workstream W3 of [the dry-run design](dry-run-design.md).
No config files are changed here: W1 owns `config/*`. Each row proposes a fix for W1 or for Jacob to decide.
Nothing in this review is a physical check.

**Compared**

- `config/live/industry-mill-live.ini`, `hm2-7i95t.hal` and `no-panel.hal` on `claude/mill-gui-foundation` at ecbfc70.
- On `main`: [Review K PDF](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/main/docs/hardware/schematics/qet/3040-Review-K.pdf) (E03, E04, E04B, E05A, E05B, E06A, E06B, E06E), [io-register.md](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/main/docs/hardware/io-register.md) rev A, the [F06 switch evidence](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/main/docs/hardware/io-register.md#axis-switch-evidence), the [drive settings](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/main/docs/hardware/photos/mach-cabinet/README.md#drive-settings), [firmware.md](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/main/docs/hardware/firmware.md) and the candidate pin file `reference/mesa/7i95t/7i95t_1pwmd.pin`.
- The LinuxCNC **2.9.10** hostmot2 sources (`hm2_eth.c`, `inmux.c`, `inm.c`, `ssr.c`, `pwmgen.c`) for pin names.

**Verdict.** The pin-by-pin wiring intent matches Review K on every connected row. Five items stop the live profile from loading or enabling. Two of them are deliberate inhibits that need a decision, not a typo fix.

## A. Blockers: the profile cannot load or enable as written

| # | Where | Finding | Proposed fix | Owner |
| --- | --- | --- | --- | --- |
| A1 | `hm2-7i95t.hal`, every `hm2_7i95.0.inm.00.*` pin (I01, I03, I05, I09 to I14) | The candidate firmware has an **InMux** module (pin file: `Module: InMux`, I/O 28 to 33), not InM. hostmot2 2.9.10 names InMux pins `hm2_7i95.0.inmux.00.input-NN` and `...-not` (`inmux.c` lines 224 and 238). `inm.00` pins will not exist, so `net` fails and HAL loading stops. | Rename `inm.00` to `inmux.00` on all nine lines. On the mill PC, confirm with `halcmd show pin hm2_7i95.0.inmux` that input numbers 0 to 23 map to IN0 to IN23. | W1 |
| A2 | INI `[JOINT_n] ENCODER_SCALE, P, I, D, FF1, DEADBAND, MAX_OUTPUT, MAX_ERROR = TBD` | `setp ... TBD` is not a number, so HAL loading stops. Scale counts (5,080 or 20,320 per inch) and gains have no F09 evidence yet. | Decide **Q-A** below. For an open-loop first air cut, remove the PID and encoder `setp` lines from the motion path and run stepgen in position mode. | Jacob, then W1 |
| A3 | `net xyz-feedback-permit` has no writer | It feeds `estop-chain.in-02` and all three `permit-*` gates, so the machine can never turn on. This is deliberate: "Keep false pending F03 to F09". | Same decision, **Q-A**. Open loop: drop the permit from the chain and enables, and keep the scales as display-only diagnostics. Closed loop: write the permit from a reviewed feedback monitor (the `config/review/millguard` model). | Jacob, then W1 |
| A4 | INI `[HM2] DRIVER = unapproved_mill_profile` | Deliberate startup inhibit. `loadrt` fails until it reads `hm2_eth`. | Change to `hm2_eth` only in the release commit for the dry run, after A1 to A3 and the hardware gates in section D. | W1 at release |
| A5 | INI `[DISPLAY] DISPLAY = dummy` | LinuxCNC 2.9 runs the DISPLAY program and shuts down when it exits. No program named `dummy` ships with 2.9.10, so the session likely ends at startup. SIM uses `./display.sh`. (Not run on a target; confirm.) | Add a live `display.sh` beside the INI that launches `launch_gui.sh live --confirm-live`, or mirrors the SIM one, and point DISPLAY at it. | W1 |

**Q-A for Jacob: open loop or closed loop for the first air cut?** Review E04B assigns the scales to position feedback, but no counts, signs or gains are qualified. **Default proposed: open loop** (stepgen `control-type 0`, `joint.N.motor-pos-fb` from `stepgen.NN.position-fb`), with scale counts shown on Diagnostics for comparison. An air cut does not cut metal, D05 only requires qualified feedback before cutting, and this removes the largest unknown from the first motion. Closed loop comes after the F09 worksheet.

## B. Differences from Review K and the register (wiring intent)

| # | Signal | Review K / register | Live HAL | Status and proposed fix |
| --- | --- | --- | --- | --- |
| B1 | I01, I03, I05 X+/Y+/Z+ home and limit | E06A: one **NC** switch per axis, sourced from X24A P02/P04/P06, pair returns C01/C03/C05 to TB6 COM. F06: no minus or separate home switch. | `input-01/03/05-not` to `pos-lim-sw-in` and `home-sw-in`. Minus ends have no switch. I00, I02, I04, I06 to I08 unused. | **Match.** NC to a sourced input reads true when clear, so `-not` is false when clear and a broken wire reads as tripped. Only the pin name changes (A1). |
| B2 | I09 ESTOP OK | E03: healthy auxiliary contact, **NO**, closed when healthy; status only. | `input-09` (plain) to `estop-chain.in-00`. | **Match.** |
| B3 | I10, I11 Cycle Start, Pause | E06B: SB1 and SB2, **NO**. | Plain inputs, debounced and edge-qualified in `mill-panel-sim.hal`. | **Match.** |
| B4 | I12 work probe | E06B: WP500 **NO** through isolated IF12, HOLD. | `probe-work` plain. `[PROBE] WORK_PROBE = 0`. | **Match while disabled.** Confirm IF12 output sense before fitting. |
| B5 | I13 tool setter | E06B: AURSNICO **NC** through isolated IF13, HOLD. | `probe-tool` plain. `[PROBE] TOOL_SETTER = 0`. | **Mismatch when fitted.** An NC setter reads true at rest. With the work probe selected, that raises `probe-fault` and aborts every probe move. Use `input-13-not` unless IF13 inverts. Not needed for the dry run. |
| B6 | I14 VFD fault | E05B: HOLD, "prove isolated fault contact". | `vfd-fault` plain, true means fault, feeds `spindle-clear`. | **Open.** Unwired reads false, which means "healthy", so it fails unsafe. Harmless while the spindle is inhibited (dry run). Before any spindle release, use an NC (healthy-closed) contact and `input-14-not`. |
| B7 | I15, I16, I17 | E05B I15 spare; E03 I16 drive fault HOLD, I17 machine-ready optional NO. | Not netted. | **Match.** |
| B8 | O00 spindle enable | E05A: OUT0+ to SPINX1A ENABLE (active low), OUT0- to logic return R05. SSR on means enabled. | `spindle-run-enable` to `ssr.00.out-00` and `pwmgen.00.enable`. | **Match.** The SSR pin name exists in 2.9.10 (`ssr.c` line 163). |
| B9 | O01 to O03 drive enables | E04: **HOLD**, optional enable interface. The photos show the drive ENA pair empty. | `x/y/z-enable` drive `ssr.00.out-01..03`. | **Harmless while unwired.** Many DM-series drives *disable* the motor when ENA is energised. If these are ever wired, check the drive's ENA sense first and set `ssr.00.invert-0N` to match. Until then the drives hold torque whenever they have power, so only the hardware stop (E03 ST1) removes torque. Note this in the checklist. |
| B10 | S01, S02 PWM and DIR | E05A: PWM0+ TB4.9 and DIR+ TB4.11 to SPINX1A, "high = CW", forward only. | `pwmgen.00.output-type 1` (PWM and Dir), value is `speed-out-abs`. | **Match on routing** (pin file TB4 8/9 and 10/11). The DIR level for a positive value is unverified. Check the SPINX1A "DIR CW" LED with the VFD run contact open, before any spindle release. |
| B11 | PWM frequency | SPINX1A manual: optimum about 20 kHz. | `PWM_FREQUENCY = 20000`. | **Match.** |
| B12 | PWM scale | VFD AI1 0 to 10 V, GDZ-80 spindle 400 Hz. | `pwmgen.00.scale = MAX_RPM = 24000`. | **Open.** 24,000 rpm at 400 Hz is right for a two-pole spindle, but the VFD's AI1 maximum-frequency parameter is unread. Not needed for the dry run. |
| B13 | M01 to M06 step and dir | E04: **common positive**: STEP0-/DIR0- (TB3.2/.4, .8/.10, .14/.16) to D1 to D3 PUL-/DIR-, TB3.6/.12/.18 5VP to the drive +5 common. Complementary legs open. | `step_type 0`, no output inversion. | **Match** per the 7I95T manual's single-ended option. Using the minus leg, the opto conducts while STEP is asserted. Check pulse polarity and the DIR sense on one axis (checklist steps 8 and 10). If an axis runs the wrong way, flip it in software with a negative `STEP_SCALE`, not by rewiring. |
| B14 | Step scale | Drives: SW5-8 = 1,600 pulses/rev (X, Y, Z). Screw lead and ratio are unrecorded (`axes.csv` is empty). | `STEP_SCALE = 8128` (Mach3 320 steps/mm). | **Consistent only if** the lead is 5 mm and the drive is direct: 1600 / 5 mm x 25.4 = 8,128. Measure 1.000 in of travel per axis with an indicator before the air cut (checklist step 10). |
| B15 | Step timing | FOYO DM504T, timing unread. | 5 µs length and space, 10 µs dir setup and hold. | **Conservative.** At 0.8 in/s it is 6.5 kHz, far below the 100 kHz limit. Keep. |
| B16 | E04B scales | TB1 QA0/QB0 .1/.4, QA1/QB1 .9/.12, QA2/QB2 .17/.20, single-ended A/B, no index. | `encoder.00..02`, quadrature, filter on. | **Match on channels.** The 7I95T encoder inputs ship as differential, so the single-ended setting is a board option. Check the manual step before trusting counts. |
| B17 | Homing | F06: one positive-end switch per axis shares home and limit. | Search +, latch -0.02 in/s, `HOME_IGNORE_LIMITS = YES`, Z first (`HOME_SEQUENCE` 0) then X and Y (1). Final HOME is 0.05 in inside the switch. | **Match.** With no minus switch, a reversed axis sign homes into the minus hard stop with nothing to stop it. There is no jog in the live profile yet, so the checklist (step 8) watches direction during the first Home with a hand on the E-stop. |
| B18 | Travel | Not measured. | X 0 to 15.5, Y 0 to 11.5, Z -3.0 to 0 in. | **Unverified draft values.** Before the air cut, measure usable stroke from each home to the minus hard stop and set the minus soft limit at least 0.25 in short of it. |
| B19 | Rapid select | E06E: code 1 = 5 %, 2 = 25 %, 3 = 50 %, 4 = 100 %. | `no-panel.hal`: `sets rapid-select 2` (25 %). | **Match.** Keep 25 % for the first air cut (design Q5). |
| B20 | Watchdog | E03 independent stop is the real safety layer. | 5 ms `watchdog.timeout_ns`, packet errors latch a trip. | **Fine.** Pin names are unchanged in 2.9.10. |

## C. Other notes (no action for the dry run)

- The `hm2-7i95t.hal` header cites LinuxCNC 2.9.6. The target is 2.9.10. The board prefix `hm2_7i95.0` is unchanged in 2.9.10 (`hm2_eth.c` lines 1288 to 1290 copy four characters). Update the comment when W1 next edits the file.
- `[HM2] CONFIG` keeps `sserial_port_0=xxxxxxxx` (all channels off). That is right while `PANEL = absent`. Enable channel 0 only when the 7I73 is fitted.
- `[AXIS_Z]` has no `OFFSET_AV_RATIO` and Z has no `eoffset` nets yet. W1 adds both for the dry-run lift.
- `spindle-qualified` has no writer, so any M3 trips the E-stop chain. W1's dry-run inhibit addresses this; spindle release stays out of scope.
- SIM uses `[AXIS_Z] MAX_LIMIT = 0.0001` and live uses `0.0`. The setter cycle already keeps 0.001 in below the limit. No change proposed.
- `no-panel.hal` disables the wheels and the GUI has no screen jog, so the live profile cannot jog until the 7I73 panel is fitted. The checklist uses homing and MDI instead. Touch-off by jogging needs the panel or a decision to add screen jog (question for Jacob).
- `tool.tbl` holds one placeholder (T1, 1.000 in). Every tool in the program must be measured and entered before the air cut (checklist step 12).

## D. Hardware gates that sit outside HAL

These come from Review K notes and STATUS. Close them before setting `DRIVER = hm2_eth`:

1. E03: trace the existing hardware stop ST1 (axis power) and ST2 (VFD). Prove that pressing E-stop removes drive power without the PC.
2. E04: check Z holding with drive power removed. If Z drops, block or support the head before any E-stop test.
3. Read back the installed firmware with mesaflash (`--readhmid`) and compare it with `7i95t_1pwmd.pin` (firmware.md).
4. F06: with the machine powered and drives off, press each switch by hand and confirm the matching `inmux.00.input-0N-not` goes true in `halshow`.
5. VFD run contact (E05B K1, HOLD) stays open for the dry run, so the spindle cannot start even if HAL commands it.
