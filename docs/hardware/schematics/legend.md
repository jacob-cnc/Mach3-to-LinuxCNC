# 3040 wiring legend · Review K

152 scheduled paths · [Filterable device legend](legend.csv) · [QElectroTech](qet/3040.qet) · [E07 schedule](connections.md) · [Conductor worksheet](conductors.csv) · [BOM](../panel-selections.md)

Search a terminal such as **TB6.16** or follow a device link. Match the sheet and path at both ends. A contact or inline fuse splits a path into **a** before and **b** after the contact. The opposite endpoint can be beyond a switch, fuse or interface. A row does not imply a direct jumper.

**HOLD** means unresolved or intentionally unused. Proposed routes are unverified. Trace only with hazardous energy isolated. Unlisted pins have no documented assignment here. See the [power map](power.md). Bus numbers are placeholders. 00 is the feed. P and R are positive and return.

[LSX X linear scale](#lsx) · [LSY Y linear scale](#lsy) · [LSZ Z linear scale](#lsz) · [F1 Inline control fuse](#f1) · [F2 Inline control fuse](#f2) · [F3 Inline control fuse](#f3) · [F4A Inline control fuse](#f4a) · [F4B Inline control fuse](#f4b) · [QF0 DIN breaker provision](#qf0) · [QF1 DIN breaker provision](#qf1) · [QF2 DIN breaker provision](#qf2) · [QF3 DIN breaker provision](#qf3) · [QF4 DIN breaker provision](#qf4) · [A1 Mesa 7I95T](#a1) · [A2 Mesa SPINX1A](#a2) · [A3 Mesa 7I73](#a3) · [XT1 40-pin breakout · C2](#xt1) · [XT2 34-pin breakout · C3](#xt2) · [SB1 Cycle Start · green](#sb1) · [SB2 Cycle Pause · red](#sb2) · [PS1 5 V logic supply](#ps1) · [X5 5 V auxiliary bus](#x5) · [PS2 24 V field supply](#ps2) · [X24A Limits and homes](#x24a) · [X24B Field contacts and status](#x24b) · [PS3 Drive supply candidate](#ps3) · [XDRV Drive bus](#xdrv) · [EMI1 Inlet filter](#emi1) · [XAC 120 VAC distribution](#xac) · [XPE Protective earth](#xpe) · [HW1 X handwheel](#hw1) · [HW2 Y handwheel](#hw2) · [HW3 Z handwheel](#hw3) · [SW1 Rapid selector](#sw1) · [SW2 Jog selector](#sw2) · [RV1 Feed override](#rv1) · [RV2 Spindle override](#rv2) · [D1 X drive](#d1) · [D2 Y drive](#d2) · [D3 Z drive](#d3) · [VFD Spindle drive](#vfd) · [K1 Spindle run interface](#k1) · [PUMPS Manual pumps](#pumps) · [FIELD Field contacts and probes](#field) · [POWER Power and bonding](#power) · [STOP Stop and reset](#stop)

[F06 survey](../io-register.md#axis-switch-evidence) matches E06A. Only I01, I03 and I05 are fitted as positive limits and homes. Leave I00, I02, I04 and I06–I08 open.

## Diagnostic index

Look up the GUI ID in the [register](../io-register.md). The sheet here is the actual drawing location. HOLD paths have no conductor. Shared returns are listed separately. Panel groups include their supply and return paths. Candidate resources are unverified and do not establish HAL bindings.

| ID | Function | Role | Candidate resource | Sheet and conductor or open path | Shared return |
|---|---|---|---|---|---|
| M01 | X step | x-step | SG0 step TB3.2/3 | E04 M01 | — |
| M02 | X dir | x-dir | SG0 dir TB3.4/5 | E04 M02 | — |
| M03 | Y step | y-step | SG1 step TB3.8/9 | E04 M03 | — |
| M04 | Y dir | y-dir | SG1 dir TB3.10/11 | E04 M04 | — |
| M05 | Z step | z-step | SG2 step TB3.14/15 | E04 M05 | — |
| M06 | Z dir | z-dir | SG2 dir TB3.16/17 | E04 M06 | — |
| S01 | Speed | spindle-pwm | PWM0 TB4.8/9 | E05A S01 | E05A S03 |
| S02 | Direction | spindle-dir | PWM0 DIR TB4.10/11 | E05A S02 | E05A S03 |
| I00 | X LIMIT MIN · reserved only, absent | x-limit-min | IN0 TB6.1 COM 3 | E06A I00 HOLD | E06A C01 (TB6.3) |
| I01 | X LIMIT MAX · also home | x-limit-max | IN1 TB6.2 COM 3 | E06A I01a / I01b | E06A C01 (TB6.3) |
| I02 | Y LIMIT MIN · reserved only, absent | y-limit-min | IN2 TB6.4 COM 6 | E06A I02 HOLD | E06A C03 (TB6.6) |
| I03 | Y LIMIT MAX · also home | y-limit-max | IN3 TB6.5 COM 6 | E06A I03a / I03b | E06A C03 (TB6.6) |
| I04 | Z LIMIT MIN · reserved only, absent | z-limit-min | IN4 TB6.7 COM 9 | E06A I04 HOLD | E06A C05 (TB6.9) |
| I05 | Z LIMIT MAX · also home | z-limit-max | IN5 TB6.8 COM 9 | E06A I05a / I05b | E06A C05 (TB6.9) |
| I06 | X HOME · reserved only, absent | x-home | IN6 TB6.10 COM 12 | E06A I06 HOLD | E06A C07 HOLD (TB6.12) |
| I07 | Y HOME · reserved only, absent | y-home | IN7 TB6.11 COM 12 | E06A I07 HOLD | E06A C07 HOLD (TB6.12) |
| I08 | Z HOME · reserved only, absent | z-home | IN8 TB6.13 COM 15 | E06B I08 HOLD | E03 C09 (TB6.15) |
| I09 | ESTOP OK | estop-ok | IN9 TB6.14 COM 15 | E03 I09a / I09b | E03 C09 (TB6.15) |
| I10 | CYCLE START | cycle-start | IN10 TB6.16 COM 18 | E06B I10a / I10b | E06B C11 (TB6.18) |
| I11 | CYCLE PAUSE | cycle-pause | IN11 TB6.17 COM 18 | E06B I11a / I11b | E06B C11 (TB6.18) |
| I12 | PROBE WORK | probe-work | IN12 TB6.19 COM 21 | E06B I12 HOLD | E06B C13 HOLD (TB6.21) |
| I13 | PROBE TOOL | probe-tool | IN13 TB6.20 COM 21 | E06B I13 HOLD | E06B C13 HOLD (TB6.21) |
| I14 | VFD FAULT | vfd-fault | IN14 TB6.22 COM 24 | E05B I14 HOLD | E05B C15 (TB6.24) |
| I15 | SPARE | unassigned | IN15 TB6.23 COM 24 | E05B I15 HOLD | E05B C15 (TB6.24) |
| I16 | DRIVE FAULT | drive-fault | IN16 TB5.1 COM 3 | E03 I16 HOLD | E03 C17 (TB5.3) |
| I17 | MACHINE READY | machine-ready | IN17 TB5.2 COM 3 | E03 I17a / I17b | E03 C17 (TB5.3) |
| O00 | SPINDLE ENABLE | spindle-enable | OUT0 TB5.13/14 | E05A O00a<br>E05A O00b | — |
| O01 | X ENABLE | x-enable | OUT1 TB5.15/16 | E04 O01 HOLD | — |
| O02 | Y ENABLE | y-enable | OUT2 TB5.17/18 | E04 O02 HOLD | — |
| O03 | Z ENABLE | z-enable | OUT3 TB5.19/20 | E04 O03 HOLD | — |
| O04 | SPARE | unassigned | OUT4 TB5.21/22 | E05B O04 HOLD | — |
| O05 | SPARE | unassigned | OUT5 TB5.23/24 | E05B O05 HOLD | — |
| P00 | MPG X | mpg-x | 7I73 ENC0 | E06D P00.1<br>E06D P00.2<br>E06D P00.3 HOLD<br>E06D P00.4 | — |
| P01 | MPG Y | mpg-y | 7I73 ENC1 | E06D P01.1<br>E06D P01.2<br>E06D P01.3 HOLD<br>E06D P01.4 | — |
| P02 | MPG Z | mpg-z | 7I73 ENC2 | E06D P02.1<br>E06D P02.2<br>E06D P02.3 HOLD<br>E06D P02.4 | — |
| P03 | FEED OVERRIDE | feed-override | 7I73 analog A | E06F P03.1<br>E06F P03.2<br>E06F P03.3 | — |
| P04 | SPINDLE OVERRIDE | spindle-override | 7I73 analog B | E06F P04.1<br>E06F P04.2<br>E06F P04.3 | — |
| P05 | RAPID SELECT | rapid-select | 7I73 selector A | E06E P05.0<br>E06E P05.1<br>E06E P05.2<br>E06E P05.3<br>E06E P05.4<br>E06E P05.5 HOLD<br>E06E P05.6 HOLD | — |
| P06 | JOG SELECT | jog-select | 7I73 selector B | E06E P06.0<br>E06E P06.1<br>E06E P06.2<br>E06E P06.3<br>E06E P06.4<br>E06E P06.5 HOLD<br>E06E P06.6 HOLD | — |

### Cabinet buttons and panel defaults

The [live draft](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/aaa1030/config/live) loads no-panel.hal. E06B cabinet contacts remain on the 7I95T. E06D-F show the proposed 7I73 installation. SIM inputs can differ.

| Path | Signal | Live draft source or behavior |
|---|---|---|
| I10 | cycle-start | 7I95T inm.00.input-10 |
| I11 | cycle-pause | 7I95T inm.00.input-11 |
| P00-P02 | mpg-x / mpg-y / mpg-z | Wheel jogging disabled (wheel-data-valid = 0) |
| P03 | feed-override | Fixed at 1.0 (100%) |
| P04 | spindle-override | Fixed at 1.0 (100%) |
| P05 | rapid-select | Fixed at 2 (25% rapid, equivalent to SW1 position 2) |
| P06 | jog-select | Fixed at 0 (invalid, no jog increment) |

When adding the panel, remove each fixed assignment as its hardware writer takes over. Keep selector positions 5 and 6 on HOLD.

### Raw scale counts

The LIVE draft shows these signed counts above the HAL table in Diagnostics. The 7I73 handwheels P00–P02 request jogs. They do not measure table position. Offline and SIM cannot confirm physical feedback.

| E04B scale | A1 TB1 pins in DE9 order (+5 V, 0 V, A, B) | Raw HAL signal | F09 start / end | Position feedback |
|---|---|---|---|---|
| [LSX](#lsx) / ENC0 | 6, 3, 1, 4 | `x-scale-counts` | `enc0_start` / `enc0_end` | `x-pos-fb` → PID X and joint 0 |
| [LSY](#lsy) / ENC1 | 14, 11, 9, 12 | `y-scale-counts` | `enc1_start` / `enc1_end` | `y-pos-fb` → PID Y and joint 1 |
| [LSZ](#lsz) / ENC2 | 22, 19, 17, 20 | `z-scale-counts` | `enc2_start` / `enc2_end` | `z-pos-fb` → PID Z and joint 2 |

Use the [F09 worksheet](../scale-readings.csv) with [independent travel evidence](../linear-scales.md). Discard interrupted readings. Leave DE9 pins 5–9 open.

### Closed-loop axis trace

Start with the [DE9 and TB1 pins](#raw-scale-counts) above. The proposed loop uses measured position for both joint and PID feedback. The step generator reports a pulse estimate, which cannot confirm table movement.

| Axis | Command | Measured feedback | PID output to velocity input | Pulse estimate | E04 step / direction / common |
|---|---|---|---|---|---|
| [LSX](#lsx) | `x-pos-cmd` from joint.0 | `x-pos-fb` from encoder.00 | `x-pid-out` → stepgen.00 | `x-pulse-estimate` | M01 A1 TB3.2 STEP0- → D1 PUL-<br>M02 A1 TB3.4 DIR0- → D1 DIR-<br>VX A1 TB3.6 5VP → D1 +5 common |
| [LSY](#lsy) | `y-pos-cmd` from joint.1 | `y-pos-fb` from encoder.01 | `y-pid-out` → stepgen.01 | `y-pulse-estimate` | M03 A1 TB3.8 STEP1- → D2 PUL-<br>M04 A1 TB3.10 DIR1- → D2 DIR-<br>VY A1 TB3.12 5VP → D2 +5 common |
| [LSZ](#lsz) | `z-pos-cmd` from joint.2 | `z-pos-fb` from encoder.02 | `z-pid-out` → stepgen.02 | `z-pulse-estimate` | M05 A1 TB3.14 STEP2- → D3 PUL-<br>M06 A1 TB3.16 DIR2- → D3 DIR-<br>VZ A1 TB3.18 5VP → D3 +5 common |

### Drive enable trace

The review fragment ends at PID and stepgen enable. The LIVE template adds an estop-enable input to each gate and assigns these SSR outputs. Those assignments do not qualify physical drive wiring.

| Joint request | Gate | Signal | LIVE SSR | E04 connection | Status |
|---|---|---|---|---|---|
| `x-amp-request` | `permit-x.and` | `x-enable` | `ssr.00.out-01` | O01 A1 TB5.15(-) / 16(+) → D1 ENA pair | HOLD |
| `y-amp-request` | `permit-y.and` | `y-enable` | `ssr.00.out-02` | O02 A1 TB5.17(-) / 18(+) → D2 ENA pair | HOLD |
| `z-amp-request` | `permit-z.and` | `z-enable` | `ssr.00.out-03` | O03 A1 TB5.19(-) / 20(+) → D3 ENA pair | HOLD |

Each gate takes the joint request and `xyz-feedback-permit`. Neither axis file supplies the permit. The optional guard fragment is outside startup. The [review HAL fragment](../../../config/review/xyz-scales.hal.in) defines the shared signals. See [scale evidence](../linear-scales.md) for the separate following-error display.

## LSX

**X linear scale**

DE9 pins 5–9 open. Verify each scale independently. See [feedback design](../linear-scales.md).

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| LSX DE9.1 +5V | A1 TB1.6 +5V | X scale / ENC0 / +5V | E04B | LSX.1 | Proposed |
| LSX DE9.2 0V | A1 TB1.3 GND | X scale / ENC0 / 0V | E04B | LSX.2 | Proposed |
| LSX DE9.3 A | A1 TB1.1 QA0 | X scale / ENC0 / A | E04B | LSX.3 | Proposed |
| LSX DE9.4 B | A1 TB1.4 QB0 | X scale / ENC0 / B | E04B | LSX.4 | Proposed |

## LSY

**Y linear scale**

DE9 pins 5–9 open. Verify each scale independently. See [feedback design](../linear-scales.md).

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| LSY DE9.1 +5V | A1 TB1.14 +5V | Y scale / ENC1 / +5V | E04B | LSY.1 | Proposed |
| LSY DE9.2 0V | A1 TB1.11 GND | Y scale / ENC1 / 0V | E04B | LSY.2 | Proposed |
| LSY DE9.3 A | A1 TB1.9 QA1 | Y scale / ENC1 / A | E04B | LSY.3 | Proposed |
| LSY DE9.4 B | A1 TB1.12 QB1 | Y scale / ENC1 / B | E04B | LSY.4 | Proposed |

## LSZ

**Z linear scale**

DE9 pins 5–9 open. Verify each scale independently. See [feedback design](../linear-scales.md).

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| LSZ DE9.1 +5V | A1 TB1.22 +5V | Z scale / ENC2 / +5V | E04B | LSZ.1 | Proposed |
| LSZ DE9.2 0V | A1 TB1.19 GND | Z scale / ENC2 / 0V | E04B | LSZ.2 | Proposed |
| LSZ DE9.3 A | A1 TB1.17 QA2 | Z scale / ENC2 / A | E04B | LSZ.3 | Proposed |
| LSZ DE9.4 B | A1 TB1.20 QB2 | Z scale / ENC2 / B | E04B | LSZ.4 | Proposed |

## F1

**Inline control fuse**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| Input | PS1 3 +5V | F1 inline fuse / 7I95T | E02 | L01a | Proposed |
| Output | A1 P3.1 +5 V | F1 inline fuse / 7I95T | E02 | L01b | Proposed |

## F2

**Inline control fuse**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| Input | X5 P01 | F2 inline fuse / SPINX1A | E02 | L03a | Proposed |
| Output | A2 TB1.6 +5 V | F2 inline fuse / SPINX1A | E02 | L03b | Proposed |

## F3

**Inline control fuse**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| Input | PS1 4 +5V | F3 inline fuse / X5 | E02 | L05a | Proposed |
| Output | X5 P00 | F3 inline fuse / X5 | E02 | L05b | Proposed |

## F4A

**Inline control fuse**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| Input | PS2 3 +24V | F4A inline fuse / X24A | E02 | F01a | Proposed |
| Output | X24A P00 | F4A inline fuse / X24A | E02 | F01b | Proposed |

## F4B

**Inline control fuse**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| Input | PS2 4 +24V | F4B inline fuse / X24B | E02 | F03a | Proposed |
| Output | X24B P00 | F4B inline fuse / X24B | E02 | F03b | Proposed |

## QF0

**DIN breaker provision**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| Line side TBD | Inlet L | QF0 DIN main provision / disconnect TBD | E01 | AC1 | HOLD |
| Load side TBD | EMI1 LINE L | QF0 DIN main provision / disconnect TBD | E01 | AC1 | HOLD |

## QF1

**DIN breaker provision**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| Line side TBD | XAC L01 | QF1 DIN breaker / PS1 | E01 | AC4 | HOLD |
| Load side TBD | PS1 5 L | QF1 DIN breaker / PS1 | E01 | AC4 | HOLD |

## QF2

**DIN breaker provision**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| Line side TBD | XAC L02 | QF2 DIN breaker / PS2 | E01 | AC5 | HOLD |
| Load side TBD | PS2 5 L | QF2 DIN breaker / PS2 | E01 | AC5 | HOLD |

## QF3

**DIN breaker provision**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| Line side TBD | XAC L03 | QF3 DIN breaker / PS3 | E01 | AC2 | HOLD |
| Load side TBD | PS3 TB1.3 L | QF3 DIN breaker / PS3 | E01 | AC2 | HOLD |

## QF4

**DIN breaker provision**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| Line side TBD | XAC L04 | QF4 DIN breaker / split feed option | E01 | AC3 | HOLD |
| Load side TBD | VFD L TBD | QF4 DIN breaker / split feed option | E01 | AC3 | HOLD |

## A1

**Mesa 7I95T**

L07 summarizes C1.7 and C1.8. Repeated references to TB4.13 and TB4.18 require a reviewed breakout. O04, O05 and I15 are spare.

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| A1 P3.1 +5 V | F1 output | F1 inline fuse / 7I95T | E02 | L01b | Proposed |
| A1 P3.2 GND | PS1 1 0L | Dedicated logic return | E02 | L02 | Proposed |
| A1 TB1.1 QA0 | LSX DE9.3 A | X scale / ENC0 / A | E04B | LSX.3 | Proposed |
| A1 TB1.3 GND | LSX DE9.2 0V | X scale / ENC0 / 0V | E04B | LSX.2 | Proposed |
| A1 TB1.4 QB0 | LSX DE9.4 B | X scale / ENC0 / B | E04B | LSX.4 | Proposed |
| A1 TB1.6 +5V | LSX DE9.1 +5V | X scale / ENC0 / +5V | E04B | LSX.1 | Proposed |
| A1 TB1.9 QA1 | LSY DE9.3 A | Y scale / ENC1 / A | E04B | LSY.3 | Proposed |
| A1 TB1.11 GND | LSY DE9.2 0V | Y scale / ENC1 / 0V | E04B | LSY.2 | Proposed |
| A1 TB1.12 QB1 | LSY DE9.4 B | Y scale / ENC1 / B | E04B | LSY.4 | Proposed |
| A1 TB1.14 +5V | LSY DE9.1 +5V | Y scale / ENC1 / +5V | E04B | LSY.1 | Proposed |
| A1 TB1.17 QA2 | LSZ DE9.3 A | Z scale / ENC2 / A | E04B | LSZ.3 | Proposed |
| A1 TB1.19 GND | LSZ DE9.2 0V | Z scale / ENC2 / 0V | E04B | LSZ.2 | Proposed |
| A1 TB1.20 QB2 | LSZ DE9.4 B | Z scale / ENC2 / B | E04B | LSZ.4 | Proposed |
| A1 TB1.22 +5V | LSZ DE9.1 +5V | Z scale / ENC2 / +5V | E04B | LSZ.1 | Proposed |
| A1 TB3.2 STEP0- | D1 PUL- | X / step | E04 | M01 | Proposed |
| A1 TB3.4 DIR0- | D1 DIR- | X / direction | E04 | M02 | Proposed |
| A1 TB3.6 5VP | D1 +5 common | X / protected +5 V | E04 | VX | Proposed |
| A1 TB3.8 STEP1- | D2 PUL- | Y / step | E04 | M03 | Proposed |
| A1 TB3.10 DIR1- | D2 DIR- | Y / direction | E04 | M04 | Proposed |
| A1 TB3.12 5VP | D2 +5 common | Y / protected +5 V | E04 | VY | Proposed |
| A1 TB3.14 STEP2- | D3 PUL- | Z / step | E04 | M05 | Proposed |
| A1 TB3.16 DIR2- | D3 DIR- | Z / direction | E04 | M06 | Proposed |
| A1 TB3.18 5VP | D3 +5 common | Z / protected +5 V | E04 | VZ | Proposed |
| A1 TB4.7 GND | A2 TB1.2 GND | Logic reference / review return path | E05A | S03 | Proposed |
| A1 TB4.9 PWM0+ | A2 TB1.3 PWM | Active high | E05A | S01 | Proposed |
| A1 TB4.11 DIR+ | A2 TB1.5 DIR | High = CW at converter | E05A | S02 | Proposed |
| A1 TB4.13 GND | A3 J1.4 GND | Pair 3 / Return branch A | E06C | C1.4 | Proposed |
| A1 TB4.13 GND | A3 J1.5 GND | Pair 3 / Return branch B | E06C | C1.5 | Proposed |
| A1 TB4.14 RX0+ | A3 J1.6 TX+ | Pair 2 / Panel to controller | E06C | C1.6 | Proposed |
| A1 TB4.15 RX0- | A3 J1.3 TX- | Pair 2 / Panel to controller | E06C | C1.3 | Proposed |
| A1 TB4.16 TX0+ | A3 J1.2 RX+ | Pair 1 / Controller to panel | E06C | C1.2 | Proposed |
| A1 TB4.17 TX0- | A3 J1.1 RX- | Pair 1 / Controller to panel | E06C | C1.1 | Proposed |
| A1 TB4.18 | A3 J1.7 and J1.8 | Via E06C only | E02 | L07 | HOLD |
| A1 TB4.18 5VP | A3 J1.7 +5 V | Pair 4 / Power branch A | E06C | C1.7 | HOLD |
| A1 TB4.18 5VP | A3 J1.8 +5 V | Pair 4 / Power branch B | E06C | C1.8 | HOLD |
| A1 TB5.1 IN16 | X24B P06 | E04 drive fault interface | E03 | I16 | HOLD |
| A1 TB5.2 IN17 | X24B P07 | Optional ready contact NO | E03 | I17b | Proposed |
| A1 TB5.3 COM16/17 | X24B R04 | Shared field common | E03 | C17 | Proposed |
| A1 TB5.13 OUT0- | X5 R05 | Switched return to logic domain | E05A | O00b | Proposed |
| A1 TB5.14 OUT0+ | A2 TB1.4 ENABLE | Low enables converter | E05A | O00a | Proposed |
| A1 TB5.15(-) / TB5.16(+) | D1 ENA pair | Optional enable interface | E04 | O01 | HOLD |
| A1 TB5.17(-) / TB5.18(+) | D2 ENA pair | Optional enable interface | E04 | O02 | HOLD |
| A1 TB5.19(-) / TB5.20(+) | D3 ENA pair | Optional enable interface | E04 | O03 | HOLD |
| A1 TB5.21(-) / TB5.22(+) | Unassigned | Spare / no spindle cooling I/O | E05B | O04 | HOLD |
| A1 TB5.23(-) / TB5.24(+) | Unassigned | Spare / no machining coolant I/O | E05B | O05 | HOLD |
| A1 TB6.1 IN0 | X24A P01 | No switch fitted | E06A | I00 | Absent · leave open |
| A1 TB6.2 IN1 | X24A P02 | X+ / home NC | E06A | I01b | Positive limit and home · NC unverified |
| A1 TB6.3 COM0/1 | X24A R01 | Pair return | E06A | C01 | Proposed |
| A1 TB6.4 IN2 | X24A P03 | No switch fitted | E06A | I02 | Absent · leave open |
| A1 TB6.5 IN3 | X24A P04 | Y+ / home NC | E06A | I03b | Positive limit and home · NC unverified |
| A1 TB6.6 COM2/3 | X24A R02 | Pair return | E06A | C03 | Proposed |
| A1 TB6.7 IN4 | X24A P05 | No switch fitted | E06A | I04 | Absent · leave open |
| A1 TB6.8 IN5 | X24A P06 | Z+ / home NC | E06A | I05b | Positive limit and home · NC unverified |
| A1 TB6.9 COM4/5 | X24A R03 | Pair return | E06A | C05 | Proposed |
| A1 TB6.10 IN6 | X24A P07 | No switch fitted | E06A | I06 | Absent · leave open |
| A1 TB6.11 IN7 | X24A P08 | No switch fitted | E06A | I07 | Absent · leave open |
| A1 TB6.12 COM6/7 | X24A R04 | Unused return | E06A | C07 | HOLD |
| A1 TB6.13 IN8 | X24B P01 | No switch fitted | E06B | I08 | Absent · leave open |
| A1 TB6.14 IN9 | X24B P02 | Healthy auxiliary / status only NO | E03 | I09b | Proposed |
| A1 TB6.15 COM8/9 | X24B R01 | I09 status return | E03 | C09 | Proposed |
| A1 TB6.16 IN10 | SB1 NO | SB1 C-NO Cycle Start NO | E06B | I10b | Proposed |
| A1 TB6.17 IN11 | SB2 NO | SB2 C-NO Cycle Pause NO | E06B | I11b | Proposed |
| A1 TB6.18 COM10/11 | X24B R02 | Pair return | E06B | C11 | Proposed |
| A1 TB6.19 IN12 | Work probe | WP500 NO / 3V cell / isolated IF12 | E06B | I12 | HOLD |
| A1 TB6.20 IN13 | Tool setter | AURSNICO NC / Y-G / isolated IF13 | E06B | I13 | HOLD |
| A1 TB6.21 COM12/13 | Matched sensor return | Field 0V only / isolated outputs | E06B | C13 | HOLD |
| A1 TB6.22 IN14 | X24B P05 | Prove isolated fault contact | E05B | I14 | HOLD |
| A1 TB6.23 IN15 | Unassigned | Spare / no spindle cooling I/O | E05B | I15 | HOLD |
| A1 TB6.24 COM14/15 | X24B R03 | Shared return | E05B | C15 | Proposed |

## A2

**Mesa SPINX1A**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| A2 TB1.1 GND | X5 R01 | Converter return | E02 | L04 | Proposed |
| A2 TB1.2 GND | A1 TB4.7 GND | Logic reference / review return path | E05A | S03 | Proposed |
| A2 TB1.3 PWM | A1 TB4.9 PWM0+ | Active high | E05A | S01 | Proposed |
| A2 TB1.4 ENABLE | A1 TB5.14 OUT0+ | Low enables converter | E05A | O00a | Proposed |
| A2 TB1.5 DIR | A1 TB4.11 DIR+ | High = CW at converter | E05A | S02 | Proposed |
| A2 TB1.6 +5 V | F2 output | F2 inline fuse / SPINX1A | E02 | L03b | Proposed |
| A2 TB2.1 SP- | VFD GND | Analog low | E05A | A01 | Proposed |
| A2 TB2.2 SPV | VFD AI1 | Speed demand | E05A | A02 | Proposed |
| A2 TB2.3 SP+ | VFD 10V | Reference supplied by VFD | E05A | A03 | Proposed |
| A2 TB2.5(-) / TB2.6(+) ENA | K1 interface input | Isolated sensing stage | E05B | R01 | HOLD |
| A2 TB2.7(-) / TB2.8(+) CW | No connection | Unallocated | E05B | R03 | HOLD |
| A2 TB2.9(-) / TB2.10(+) CCW | No connection | Unallocated | E05B | R04 | HOLD |

## A3

**Mesa 7I73**

P2.7–10 need external bias before using reserved throws. AVDD is the analog reference.

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| A3 J1.1 RX- | A1 TB4.17 TX0- | Pair 1 / Controller to panel | E06C | C1.1 | Proposed |
| A3 J1.2 RX+ | A1 TB4.16 TX0+ | Pair 1 / Controller to panel | E06C | C1.2 | Proposed |
| A3 J1.3 TX- | A1 TB4.15 RX0- | Pair 2 / Panel to controller | E06C | C1.3 | Proposed |
| A3 J1.4 GND | A1 TB4.13 GND | Pair 3 / Return branch A | E06C | C1.4 | Proposed |
| A3 J1.5 GND | A1 TB4.13 GND | Pair 3 / Return branch B | E06C | C1.5 | Proposed |
| A3 J1.6 TX+ | A1 TB4.14 RX0+ | Pair 2 / Panel to controller | E06C | C1.6 | Proposed |
| A3 J1.7 +5 V | A1 TB4.18 5VP | Pair 4 / Power branch A | E06C | C1.7 | HOLD |
| A3 J1.7 and J1.8 | A1 TB4.18 | Via E06C only | E02 | L07 | HOLD |
| A3 J1.8 +5 V | A1 TB4.18 5VP | Pair 4 / Power branch B | E06C | C1.8 | HOLD |
| A3 P1.1 GND | SW1 C | XT1.1 / C2 / Rapid / Common | E06E | P05.0 | Proposed |
| A3 P1.2 GND | SW2 C | XT1.2 / C2 / Jog / Common | E06E | P06.0 | Proposed |
| A3 P1.11 IN16 | SW1 1 | XT1.11 / C2 / Rapid / 5% | E06E | P05.1 | Proposed |
| A3 P1.12 IN17 | SW1 2 | XT1.12 / C2 / Rapid / 25% | E06E | P05.2 | Proposed |
| A3 P1.13 IN18 | SW1 3 | XT1.13 / C2 / Rapid / 50% | E06E | P05.3 | Proposed |
| A3 P1.14 IN19 | SW1 4 | XT1.14 / C2 / Rapid / 100% | E06E | P05.4 | Proposed |
| A3 P1.15 IN20 | SW2 1 | XT1.15 / C2 / Jog / 1 | E06E | P06.1 | Proposed |
| A3 P1.16 IN21 | SW2 2 | XT1.16 / C2 / Jog / 2 | E06E | P06.2 | Proposed |
| A3 P1.17 IN22 | SW2 3 | XT1.17 / C2 / Jog / 3 | E06E | P06.3 | Proposed |
| A3 P1.18 IN23 | SW2 4 | XT1.18 / C2 / Jog / 4 | E06E | P06.4 | Proposed |
| A3 P2.1 GND | RV1 CCW | XT2.1 / C3 / Feed / low | E06F | P03.1 | Proposed |
| A3 P2.2 GND | RV2 CCW | XT2.2 / C3 / Spindle / low | E06F | P04.1 | Proposed |
| A3 P2.3 IN0 | RV1 Wiper | XT2.3 / C3 / Feed / demand | E06F | P03.2 | Proposed |
| A3 P2.4 IN1 | RV2 Wiper | XT2.4 / C3 / Spindle / demand | E06F | P04.2 | Proposed |
| A3 P2.7 IN4 | SW1 5 | XT2.7 / C3 / Reserved / external pull-up TBD | E06E | P05.5 | HOLD |
| A3 P2.8 IN5 | SW1 6 | XT2.8 / C3 / Reserved / external pull-up TBD | E06E | P05.6 | HOLD |
| A3 P2.9 IN6 | SW2 5 | XT2.9 / C3 / Reserved / external pull-up TBD | E06E | P06.5 | HOLD |
| A3 P2.10 IN7 | SW2 6 | XT2.10 / C3 / Reserved / external pull-up TBD | E06E | P06.6 | HOLD |
| A3 P2.11 AVDD | RV1 CW | XT2.11 / C3 / Feed / high | E06F | P03.3 | Proposed |
| A3 P2.12 AVDD | RV2 CW | XT2.12 / C3 / Spindle / high | E06F | P04.3 | Proposed |
| A3 P2.14 ENC0A | HW1 A | XT2.14 / C3 / X wheel / A | E06D | P00.1 | Proposed |
| A3 P2.15 ENC0B | HW1 B | XT2.15 / C3 / X wheel / B | E06D | P00.2 | Proposed |
| A3 P2.16 ENC1A | HW2 A | XT2.16 / C3 / Y wheel / A | E06D | P01.1 | Proposed |
| A3 P2.17 ENC1B | HW2 B | XT2.17 / C3 / Y wheel / B | E06D | P01.2 | Proposed |
| A3 P2.18 ENC2A | HW3 A | XT2.18 / C3 / Z wheel / A | E06D | P02.1 | Proposed |
| A3 P2.19 ENC2B | HW3 B | XT2.19 / C3 / Z wheel / B | E06D | P02.2 | Proposed |

## XT1

**40-pin breakout · C2**

Proposed 1:1 numbering. Read the printed odd/even terminal IDs. Verify the disconnected assembly before use. Unused pins may carry power. [Cable checks](../panel-bom.md#ribbon-breakouts) · [Mesa pin tables](https://www.mesanet.com/pdf/parallel/7i73man.pdf)

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| XT1.1 | C2 → A3 P1.1 GND | SW1 C · Rapid / Common | E06E | P05.0 | Proposed |
| XT1.2 | C2 → A3 P1.2 GND | SW2 C · Jog / Common | E06E | P06.0 | Proposed |
| XT1.3 | C2 → A3 P1.3 KEY0 | Leave field side open | — | — | Unused |
| XT1.4 | C2 → A3 P1.4 KEY1 | Leave field side open | — | — | Unused |
| XT1.5 | C2 → A3 P1.5 KEY2 | Leave field side open | — | — | Unused |
| XT1.6 | C2 → A3 P1.6 KEY3 | Leave field side open | — | — | Unused |
| XT1.7 | C2 → A3 P1.7 KEY4 | Leave field side open | — | — | Unused |
| XT1.8 | C2 → A3 P1.8 KEY5 | Leave field side open | — | — | Unused |
| XT1.9 | C2 → A3 P1.9 KEY6 | Leave field side open | — | — | Unused |
| XT1.10 | C2 → A3 P1.10 KEY7 | Leave field side open | — | — | Unused |
| XT1.11 | C2 → A3 P1.11 IN16 | SW1 1 · Rapid / 5% | E06E | P05.1 | Proposed |
| XT1.12 | C2 → A3 P1.12 IN17 | SW1 2 · Rapid / 25% | E06E | P05.2 | Proposed |
| XT1.13 | C2 → A3 P1.13 IN18 | SW1 3 · Rapid / 50% | E06E | P05.3 | Proposed |
| XT1.14 | C2 → A3 P1.14 IN19 | SW1 4 · Rapid / 100% | E06E | P05.4 | Proposed |
| XT1.15 | C2 → A3 P1.15 IN20 | SW2 1 · Jog / 1 | E06E | P06.1 | Proposed |
| XT1.16 | C2 → A3 P1.16 IN21 | SW2 2 · Jog / 2 | E06E | P06.2 | Proposed |
| XT1.17 | C2 → A3 P1.17 IN22 | SW2 3 · Jog / 3 | E06E | P06.3 | Proposed |
| XT1.18 | C2 → A3 P1.18 IN23 | SW2 4 · Jog / 4 | E06E | P06.4 | Proposed |
| XT1.19 | C2 → A3 P1.19 GND | Leave field side open | — | — | Unused |
| XT1.20 | C2 → A3 P1.20 RES | Leave field side open | — | — | Unused |
| XT1.21 | C2 → A3 P1.21 RES | Leave field side open | — | — | Unused |
| XT1.22 | C2 → A3 P1.22 RES | Leave field side open | — | — | Unused |
| XT1.23 | C2 → A3 P1.23 RES | Leave field side open | — | — | Unused |
| XT1.24 | C2 → A3 P1.24 GND | Leave field side open | — | — | Unused |
| XT1.25 | C2 → A3 P1.25 +5V | Leave field side open | — | — | Unused |
| XT1.26 | C2 → A3 P1.26 RES | Leave field side open | — | — | Unused |
| XT1.27 | C2 → A3 P1.27 GND | Leave field side open | — | — | Unused |
| XT1.28 | C2 → A3 P1.28 +5V | Leave field side open | — | — | Unused |
| XT1.29 | C2 → A3 P1.29 LCD11 | Leave field side open | — | — | Unused |
| XT1.30 | C2 → A3 P1.30 LCD10 | Leave field side open | — | — | Unused |
| XT1.31 | C2 → A3 P1.31 LCD9 | Leave field side open | — | — | Unused |
| XT1.32 | C2 → A3 P1.32 LCD8 | Leave field side open | — | — | Unused |
| XT1.33 | C2 → A3 P1.33 LCD0 | Leave field side open | — | — | Unused |
| XT1.34 | C2 → A3 P1.34 LCD1 | Leave field side open | — | — | Unused |
| XT1.35 | C2 → A3 P1.35 LCD2 | Leave field side open | — | — | Unused |
| XT1.36 | C2 → A3 P1.36 LCD3 | Leave field side open | — | — | Unused |
| XT1.37 | C2 → A3 P1.37 LCD4 | Leave field side open | — | — | Unused |
| XT1.38 | C2 → A3 P1.38 LCD5 | Leave field side open | — | — | Unused |
| XT1.39 | C2 → A3 P1.39 LCD6 | Leave field side open | — | — | Unused |
| XT1.40 | C2 → A3 P1.40 LCD7 | Leave field side open | — | — | Unused |

## XT2

**34-pin breakout · C3**

Proposed 1:1 numbering. Read the printed odd/even terminal IDs. Verify the disconnected assembly before use. Unused pins may carry power. [Cable checks](../panel-bom.md#ribbon-breakouts) · [Mesa pin tables](https://www.mesanet.com/pdf/parallel/7i73man.pdf)

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| XT2.1 | C3 → A3 P2.1 GND | RV1 CCW · Feed / low | E06F | P03.1 | Proposed |
| XT2.2 | C3 → A3 P2.2 GND | RV2 CCW · Spindle / low | E06F | P04.1 | Proposed |
| XT2.3 | C3 → A3 P2.3 IN0 | RV1 Wiper · Feed / demand | E06F | P03.2 | Proposed |
| XT2.4 | C3 → A3 P2.4 IN1 | RV2 Wiper · Spindle / demand | E06F | P04.2 | Proposed |
| XT2.5 | C3 → A3 P2.5 IN2 | Leave field side open | — | — | Unused |
| XT2.6 | C3 → A3 P2.6 IN3 | Leave field side open | — | — | Unused |
| XT2.7 | C3 → A3 P2.7 IN4 | SW1 5 · Reserved / external pull-up TBD | E06E | P05.5 | HOLD |
| XT2.8 | C3 → A3 P2.8 IN5 | SW1 6 · Reserved / external pull-up TBD | E06E | P05.6 | HOLD |
| XT2.9 | C3 → A3 P2.9 IN6 | SW2 5 · Reserved / external pull-up TBD | E06E | P06.5 | HOLD |
| XT2.10 | C3 → A3 P2.10 IN7 | SW2 6 · Reserved / external pull-up TBD | E06E | P06.6 | HOLD |
| XT2.11 | C3 → A3 P2.11 AVDD | RV1 CW · Feed / high | E06F | P03.3 | Proposed |
| XT2.12 | C3 → A3 P2.12 AVDD | RV2 CW · Spindle / high | E06F | P04.3 | Proposed |
| XT2.13 | C3 → A3 P2.13 GND | Leave field side open | — | — | Unused |
| XT2.14 | C3 → A3 P2.14 ENC0A | HW1 A · X wheel / A | E06D | P00.1 | Proposed |
| XT2.15 | C3 → A3 P2.15 ENC0B | HW1 B · X wheel / B | E06D | P00.2 | Proposed |
| XT2.16 | C3 → A3 P2.16 ENC1A | HW2 A · Y wheel / A | E06D | P01.1 | Proposed |
| XT2.17 | C3 → A3 P2.17 ENC1B | HW2 B · Y wheel / B | E06D | P01.2 | Proposed |
| XT2.18 | C3 → A3 P2.18 ENC2A | HW3 A · Z wheel / A | E06D | P02.1 | Proposed |
| XT2.19 | C3 → A3 P2.19 ENC2B | HW3 B · Z wheel / B | E06D | P02.2 | Proposed |
| XT2.20 | C3 → A3 P2.20 IN14 | Leave field side open | — | — | Unused |
| XT2.21 | C3 → A3 P2.21 IN15 | Leave field side open | — | — | Unused |
| XT2.22 | C3 → A3 P2.22 GND | Leave field side open | — | — | Unused |
| XT2.23 | C3 → A3 P2.23 OUT0 | Leave field side open | — | — | Unused |
| XT2.24 | C3 → A3 P2.24 GND | Leave field side open | — | — | Unused |
| XT2.25 | C3 → A3 P2.25 OUT1 | Leave field side open | — | — | Unused |
| XT2.26 | C3 → A3 P2.26 GND | Leave field side open | — | — | Unused |
| XT2.27 | C3 → A3 P2.27 /COMM | Leave field side open | — | — | Unused |
| XT2.28 | C3 → A3 P2.28 /FAULT | Leave field side open | — | — | Unused |
| XT2.29 | C3 → A3 P2.29 3.3V | Leave field side open | — | — | Unused |
| XT2.30 | C3 → A3 P2.30 GND | Leave field side open | — | — | Unused |
| XT2.31 | C3 → A3 P2.31 OD0 | Leave field side open | — | — | Unused |
| XT2.32 | C3 → A3 P2.32 +5V | Leave field side open | — | — | Unused |
| XT2.33 | C3 → A3 P2.33 OD1 | Leave field side open | — | — | Unused |
| XT2.34 | C3 → A3 P2.34 +5V | Leave field side open | — | — | Unused |

## SB1

**Cycle Start · green**

Harness colors from listing only. Verify actual contact continuity and LED polarity. Red and black are separate leads.

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| C · green | X24B P03 | SB1 C-NO Cycle Start NO | E06B | I10a | Proposed |
| NC · white | Unused | Isolate separately | E06B | — | HOLD |
| NO · yellow | A1 TB6.16 IN10 | SB1 C-NO Cycle Start NO | E06B | I10b | Proposed |
| SB1 LED+ red | Unassigned | Ring lead · isolated | E06B | SB1L | HOLD |
| SB1 LED- black | Unassigned | Ring lead · isolated | E06B | SB1L | HOLD |

## SB2

**Cycle Pause · red**

Harness colors from listing only. Verify actual contact continuity and LED polarity. Red and black are separate leads.

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| C · green | X24B P04 | SB2 C-NO Cycle Pause NO | E06B | I11a | Proposed |
| NC · white | Unused | Isolate separately | E06B | — | HOLD |
| NO · yellow | A1 TB6.17 IN11 | SB2 C-NO Cycle Pause NO | E06B | I11b | Proposed |
| SB2 LED+ red | Unassigned | Ring lead · isolated | E06B | SB2L | HOLD |
| SB2 LED- black | Unassigned | Ring lead · isolated | E06B | SB2L | HOLD |

## PS1

**5 V logic supply**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| PS1 1 0L | A1 P3.2 GND | Dedicated logic return | E02 | L02 | Proposed |
| PS1 2 0L | X5 R00 | Auxiliary return | E02 | L06 | Proposed |
| PS1 3 +5V | F1 input | F1 inline fuse / 7I95T | E02 | L01a | Proposed |
| PS1 4 +5V | F3 input | F3 inline fuse / X5 | E02 | L05a | Proposed |
| PS1 5 L | XAC L01 | QF1 DIN breaker / PS1 | E01 | AC4 | HOLD |
| PS1 6 N | XAC N01 | Matched neutral | E01 | AC4N | HOLD |

## X5

**5 V auxiliary bus**

F3 auxiliary branch. P01/R01 serve A2, 02–04 serve the wheels and R05 returns the enable switch. A1 has its own supply pair.

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| X5 P00 | F3 output | F3 inline fuse / X5 | E02 | L05b | Proposed |
| X5 P01 | F2 input | F2 inline fuse / SPINX1A | E02 | L03a | Proposed |
| X5 P02 | HW1 V+ | X wheel / V+ | E06D | P00.3 | HOLD |
| X5 P03 | HW2 V+ | Y wheel / V+ | E06D | P01.3 | HOLD |
| X5 P04 | HW3 V+ | Z wheel / V+ | E06D | P02.3 | HOLD |
| X5 P05 | No wire | Unallocated landing | — | — | Spare |
| X5 P06 | No wire | Unallocated landing | — | — | Spare |
| X5 R00 | PS1 2 0L | Auxiliary return | E02 | L06 | Proposed |
| X5 R01 | A2 TB1.1 GND | Converter return | E02 | L04 | Proposed |
| X5 R02 | HW1 0 V | X wheel / 0 V | E06D | P00.4 | Proposed |
| X5 R03 | HW2 0 V | Y wheel / 0 V | E06D | P01.4 | Proposed |
| X5 R04 | HW3 0 V | Z wheel / 0 V | E06D | P02.4 | Proposed |
| X5 R05 | A1 TB5.13 OUT0- | Switched return to logic domain | E05A | O00b | Proposed |
| X5 R06 | No wire | Unallocated landing | — | — | Spare |

## PS2

**24 V field supply**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| PS2 1 0F | X24A R00 | Field return | E02 | F02 | Proposed |
| PS2 2 0F | X24B R00 | Field return | E02 | F04 | Proposed |
| PS2 3 +24V | F4A input | F4A inline fuse / X24A | E02 | F01a | Proposed |
| PS2 4 +24V | F4B input | F4B inline fuse / X24B | E02 | F03a | Proposed |
| PS2 5 L | XAC L02 | QF2 DIN breaker / PS2 | E01 | AC5 | HOLD |
| PS2 6 N | XAC N02 | Matched neutral | E01 | AC5N | HOLD |

## X24A

**Limits and homes**

Same PS2 source as X24B. P and R are separate rails.

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| X24A P00 | F4A output | F4A inline fuse / X24A | E02 | F01b | Proposed |
| X24A P01 | A1 TB6.1 IN0 | No switch fitted | E06A | I00 | Absent · leave open |
| X24A P02 | A1 TB6.2 IN1 | X+ / home NC | E06A | I01a | Positive limit and home · NC unverified |
| X24A P03 | A1 TB6.4 IN2 | No switch fitted | E06A | I02 | Absent · leave open |
| X24A P04 | A1 TB6.5 IN3 | Y+ / home NC | E06A | I03a | Positive limit and home · NC unverified |
| X24A P05 | A1 TB6.7 IN4 | No switch fitted | E06A | I04 | Absent · leave open |
| X24A P06 | A1 TB6.8 IN5 | Z+ / home NC | E06A | I05a | Positive limit and home · NC unverified |
| X24A P07 | A1 TB6.10 IN6 | No switch fitted | E06A | I06 | Absent · leave open |
| X24A P08 | A1 TB6.11 IN7 | No switch fitted | E06A | I07 | Absent · leave open |
| X24A P09 | No wire | Unallocated landing | — | — | Spare |
| X24A P10 | No wire | Unallocated landing | — | — | Spare |
| X24A R00 | PS2 1 0F | Field return | E02 | F02 | Proposed |
| X24A R01 | A1 TB6.3 COM0/1 | Pair return | E06A | C01 | Proposed |
| X24A R02 | A1 TB6.6 COM2/3 | Pair return | E06A | C03 | Proposed |
| X24A R03 | A1 TB6.9 COM4/5 | Pair return | E06A | C05 | Proposed |
| X24A R04 | A1 TB6.12 COM6/7 | Unused return | E06A | C07 | HOLD |
| X24A R05 | No wire | Unallocated landing | — | — | Spare |
| X24A R06 | No wire | Unallocated landing | — | — | Spare |
| X24A R07 | No wire | Unallocated landing | — | — | Spare |
| X24A R08 | No wire | Unallocated landing | — | — | Spare |
| X24A R09 | No wire | Unallocated landing | — | — | Spare |
| X24A R10 | No wire | Unallocated landing | — | — | Spare |

## X24B

**Field contacts and status**

Shares PS2 with X24A. The status and button returns are shared per Mesa input pair.

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| X24B P00 | F4B output | F4B inline fuse / X24B | E02 | F03b | Proposed |
| X24B P01 | A1 TB6.13 IN8 | No switch fitted | E06B | I08 | Absent · leave open |
| X24B P02 | A1 TB6.14 IN9 | Healthy auxiliary / status only NO | E03 | I09a | Proposed |
| X24B P03 | SB1 C | SB1 C-NO Cycle Start NO | E06B | I10a | Proposed |
| X24B P04 | SB2 C | SB2 C-NO Cycle Pause NO | E06B | I11a | Proposed |
| X24B P05 | A1 TB6.22 IN14 | Prove isolated fault contact | E05B | I14 | HOLD |
| X24B P06 | A1 TB5.1 IN16 | E04 drive fault interface | E03 | I16 | HOLD |
| X24B P07 | A1 TB5.2 IN17 | Optional ready contact NO | E03 | I17a | Proposed |
| X24B P08 | No wire | Unallocated landing | — | — | Spare |
| X24B P09 | No wire | Unallocated landing | — | — | Spare |
| X24B P10 | No wire | Unallocated landing | — | — | Spare |
| X24B R00 | PS2 2 0F | Field return | E02 | F04 | Proposed |
| X24B R01 | A1 TB6.15 COM8/9 | I09 status return | E03 | C09 | Proposed |
| X24B R02 | A1 TB6.18 COM10/11 | Pair return | E06B | C11 | Proposed |
| X24B R03 | A1 TB6.24 COM14/15 | Shared return | E05B | C15 | Proposed |
| X24B R04 | A1 TB5.3 COM16/17 | Shared field common | E03 | C17 | Proposed |
| X24B R05 | No wire | Unallocated landing | — | — | Spare |
| X24B R06 | No wire | Unallocated landing | — | — | Spare |
| X24B R07 | No wire | Unallocated landing | — | — | Spare |
| X24B R08 | No wire | Unallocated landing | — | — | Spare |
| X24B R09 | No wire | Unallocated landing | — | — | Spare |
| X24B R10 | No wire | Unallocated landing | — | — | Spare |

## PS3

**Drive supply candidate**

NDR-480-24 footprint only. TB2.2 and TB2.4 are spare, potentially energized terminals.

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| PS3 TB1.1 FG | XPE 05 | Bond provision / verify hardware | E01B | PE6 | HOLD |
| PS3 TB1.2 N | XAC N03 | Matched neutral | E01 | AC2N | HOLD |
| PS3 TB1.3 L | XAC L03 | QF3 DIN breaker / PS3 | E01 | AC2 | HOLD |
| PS3 TB2.1 +V | XDRV P00 | Drive feed / verify terminal capacity | E02B | DV1 | HOLD |
| PS3 TB2.2 | No wire | Unallocated landing | — | — | Spare |
| PS3 TB2.3 -V | XDRV R00 | Drive return / verify terminal capacity | E02B | DV2 | HOLD |
| PS3 TB2.4 | No wire | Unallocated landing | — | — | Spare |

## XDRV

**Drive bus**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| XDRV P00 | PS3 TB2.1 +V | Drive feed / verify terminal capacity | E02B | DV1 | HOLD |
| XDRV P01 | D1 VIN+ TBD | X / branch protection TBD | E02B | DVXP | HOLD |
| XDRV P02 | D2 VIN+ TBD | Y / branch protection TBD | E02B | DVYP | HOLD |
| XDRV P03 | D3 VIN+ TBD | Z / branch protection TBD | E02B | DVZP | HOLD |
| XDRV P04 | No wire | Unallocated landing | — | — | Spare |
| XDRV R00 | PS3 TB2.3 -V | Drive return / verify terminal capacity | E02B | DV2 | HOLD |
| XDRV R01 | D1 VIN- TBD | X / dedicated return | E02B | DVXR | HOLD |
| XDRV R02 | D2 VIN- TBD | Y / dedicated return | E02B | DVYR | HOLD |
| XDRV R03 | D3 VIN- TBD | Z / dedicated return | E02B | DVZR | HOLD |
| XDRV R04 | No wire | Unallocated landing | — | — | Spare |

## EMI1

**Inlet filter**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| EMI1 LINE L | Inlet L | QF0 DIN main provision / disconnect TBD | E01 | AC1 | HOLD |
| EMI1 LINE N | Inlet N | Neutral / disconnect review | E01 | AC1N | HOLD |
| EMI1 LOAD L | XAC L00 | Filtered line | E01 | AC0 | HOLD |
| EMI1 LOAD N | XAC N00 | Filtered neutral | E01 | AC0N | HOLD |
| EMI1 PE | XPE 01 | Bond provision / verify hardware | E01B | PE2 | HOLD |

## XAC

**120 VAC distribution**

Filter load side. Separate line and neutral rails. Confirm VFD input rating before release.

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| XAC L00 | EMI1 LOAD L | Filtered line | E01 | AC0 | HOLD |
| XAC L01 | PS1 5 L | QF1 DIN breaker / PS1 | E01 | AC4 | HOLD |
| XAC L02 | PS2 5 L | QF2 DIN breaker / PS2 | E01 | AC5 | HOLD |
| XAC L03 | PS3 TB1.3 L | QF3 DIN breaker / PS3 | E01 | AC2 | HOLD |
| XAC L04 | VFD L TBD | QF4 DIN breaker / split feed option | E01 | AC3 | HOLD |
| XAC L05 | No wire | Unallocated landing | — | — | Spare |
| XAC N00 | EMI1 LOAD N | Filtered neutral | E01 | AC0N | HOLD |
| XAC N01 | PS1 6 N | Matched neutral | E01 | AC4N | HOLD |
| XAC N02 | PS2 6 N | Matched neutral | E01 | AC5N | HOLD |
| XAC N03 | PS3 TB1.2 N | Matched neutral | E01 | AC2N | HOLD |
| XAC N04 | VFD N TBD | Matched neutral | E01 | AC3N | HOLD |
| XAC N05 | No wire | Unallocated landing | — | — | Spare |

## XPE

**Protective earth**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| XPE 00 | Inlet PE | Protective earth entry | E01B | PE1 | HOLD |
| XPE 01 | EMI1 PE | Bond provision / verify hardware | E01B | PE2 | HOLD |
| XPE 02 | Cabinet bond | Bond provision / verify hardware | E01B | PE3 | HOLD |
| XPE 03 | Door bond | Bond provision / verify hardware | E01B | PE4 | HOLD |
| XPE 04 | Backplate bond | Bond provision / verify hardware | E01B | PE5 | HOLD |
| XPE 05 | PS3 TB1.1 FG | Bond provision / verify hardware | E01B | PE6 | HOLD |
| XPE 06 | VFD PE | Bond provision / verify hardware | E01B | PE7 | HOLD |
| XPE 07 | Machine frame | Bond provision / verify hardware | E01B | PE8 | HOLD |
| XPE 08 | No wire | Unallocated landing | — | — | Spare |
| XPE 09 | No wire | Unallocated landing | — | — | Spare |

## HW1

**X handwheel**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| HW1 0 V | X5 R02 | X wheel / 0 V | E06D | P00.4 | Proposed |
| HW1 A | A3 P2.14 ENC0A | XT2.14 / C3 / X wheel / A | E06D | P00.1 | Proposed |
| HW1 B | A3 P2.15 ENC0B | XT2.15 / C3 / X wheel / B | E06D | P00.2 | Proposed |
| HW1 V+ | X5 P02 | X wheel / V+ | E06D | P00.3 | HOLD |

## HW2

**Y handwheel**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| HW2 0 V | X5 R03 | Y wheel / 0 V | E06D | P01.4 | Proposed |
| HW2 A | A3 P2.16 ENC1A | XT2.16 / C3 / Y wheel / A | E06D | P01.1 | Proposed |
| HW2 B | A3 P2.17 ENC1B | XT2.17 / C3 / Y wheel / B | E06D | P01.2 | Proposed |
| HW2 V+ | X5 P03 | Y wheel / V+ | E06D | P01.3 | HOLD |

## HW3

**Z handwheel**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| HW3 0 V | X5 R04 | Z wheel / 0 V | E06D | P02.4 | Proposed |
| HW3 A | A3 P2.18 ENC2A | XT2.18 / C3 / Z wheel / A | E06D | P02.1 | Proposed |
| HW3 B | A3 P2.19 ENC2B | XT2.19 / C3 / Z wheel / B | E06D | P02.2 | Proposed |
| HW3 V+ | X5 P04 | Z wheel / V+ | E06D | P02.3 | HOLD |

## SW1

**Rapid selector**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| SW1 1 | A3 P1.11 IN16 | XT1.11 / C2 / Rapid / 5% | E06E | P05.1 | Proposed |
| SW1 2 | A3 P1.12 IN17 | XT1.12 / C2 / Rapid / 25% | E06E | P05.2 | Proposed |
| SW1 3 | A3 P1.13 IN18 | XT1.13 / C2 / Rapid / 50% | E06E | P05.3 | Proposed |
| SW1 4 | A3 P1.14 IN19 | XT1.14 / C2 / Rapid / 100% | E06E | P05.4 | Proposed |
| SW1 5 | A3 P2.7 IN4 | XT2.7 / C3 / Reserved / external pull-up TBD | E06E | P05.5 | HOLD |
| SW1 6 | A3 P2.8 IN5 | XT2.8 / C3 / Reserved / external pull-up TBD | E06E | P05.6 | HOLD |
| SW1 C | A3 P1.1 GND | XT1.1 / C2 / Rapid / Common | E06E | P05.0 | Proposed |

## SW2

**Jog selector**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| SW2 1 | A3 P1.15 IN20 | XT1.15 / C2 / Jog / 1 | E06E | P06.1 | Proposed |
| SW2 2 | A3 P1.16 IN21 | XT1.16 / C2 / Jog / 2 | E06E | P06.2 | Proposed |
| SW2 3 | A3 P1.17 IN22 | XT1.17 / C2 / Jog / 3 | E06E | P06.3 | Proposed |
| SW2 4 | A3 P1.18 IN23 | XT1.18 / C2 / Jog / 4 | E06E | P06.4 | Proposed |
| SW2 5 | A3 P2.9 IN6 | XT2.9 / C3 / Reserved / external pull-up TBD | E06E | P06.5 | HOLD |
| SW2 6 | A3 P2.10 IN7 | XT2.10 / C3 / Reserved / external pull-up TBD | E06E | P06.6 | HOLD |
| SW2 C | A3 P1.2 GND | XT1.2 / C2 / Jog / Common | E06E | P06.0 | Proposed |

## RV1

**Feed override**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| RV1 CCW | A3 P2.1 GND | XT2.1 / C3 / Feed / low | E06F | P03.1 | Proposed |
| RV1 CW | A3 P2.11 AVDD | XT2.11 / C3 / Feed / high | E06F | P03.3 | Proposed |
| RV1 Wiper | A3 P2.3 IN0 | XT2.3 / C3 / Feed / demand | E06F | P03.2 | Proposed |

## RV2

**Spindle override**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| RV2 CCW | A3 P2.2 GND | XT2.2 / C3 / Spindle / low | E06F | P04.1 | Proposed |
| RV2 CW | A3 P2.12 AVDD | XT2.12 / C3 / Spindle / high | E06F | P04.3 | Proposed |
| RV2 Wiper | A3 P2.4 IN1 | XT2.4 / C3 / Spindle / demand | E06F | P04.2 | Proposed |

## D1

**X drive**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| D1 +5 common | A1 TB3.6 5VP | X / protected +5 V | E04 | VX | Proposed |
| D1 DIR- | A1 TB3.4 DIR0- | X / direction | E04 | M02 | Proposed |
| D1 ENA pair | A1 TB5.15(-) / TB5.16(+) | Optional enable interface | E04 | O01 | HOLD |
| D1 PUL- | A1 TB3.2 STEP0- | X / step | E04 | M01 | Proposed |
| D1 VIN+ TBD | XDRV P01 | X / branch protection TBD | E02B | DVXP | HOLD |
| D1 VIN- TBD | XDRV R01 | X / dedicated return | E02B | DVXR | HOLD |

## D2

**Y drive**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| D2 +5 common | A1 TB3.12 5VP | Y / protected +5 V | E04 | VY | Proposed |
| D2 DIR- | A1 TB3.10 DIR1- | Y / direction | E04 | M04 | Proposed |
| D2 ENA pair | A1 TB5.17(-) / TB5.18(+) | Optional enable interface | E04 | O02 | HOLD |
| D2 PUL- | A1 TB3.8 STEP1- | Y / step | E04 | M03 | Proposed |
| D2 VIN+ TBD | XDRV P02 | Y / branch protection TBD | E02B | DVYP | HOLD |
| D2 VIN- TBD | XDRV R02 | Y / dedicated return | E02B | DVYR | HOLD |

## D3

**Z drive**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| D3 +5 common | A1 TB3.18 5VP | Z / protected +5 V | E04 | VZ | Proposed |
| D3 DIR- | A1 TB3.16 DIR2- | Z / direction | E04 | M06 | Proposed |
| D3 ENA pair | A1 TB5.19(-) / TB5.20(+) | Optional enable interface | E04 | O03 | HOLD |
| D3 PUL- | A1 TB3.14 STEP2- | Z / step | E04 | M05 | Proposed |
| D3 VIN+ TBD | XDRV P03 | Z / branch protection TBD | E02B | DVZP | HOLD |
| D3 VIN- TBD | XDRV R03 | Z / dedicated return | E02B | DVZR | HOLD |

## VFD

**Spindle drive**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| VFD 10V | A2 TB2.3 SP+ | Reference supplied by VFD | E05A | A03 | Proposed |
| VFD AI1 | A2 TB2.2 SPV | Speed demand | E05A | A02 | Proposed |
| VFD GND | A2 TB2.1 SP- | Analog low | E05A | A01 | Proposed |
| VFD L TBD | XAC L04 | QF4 DIN breaker / split feed option | E01 | AC3 | HOLD |
| VFD N TBD | XAC N04 | Matched neutral | E01 | AC3N | HOLD |
| VFD PE | XPE 06 | Bond provision / verify hardware | E01B | PE7 | HOLD |
| VFD X1 / COM | K1 isolated NO contact | Verify X1 mode and COM | E05B | R02 | HOLD |
| VFD motor PE TBD | Spindle frame PE | Verify motor cable protective conductor | E01B | PE9 | HOLD |
| VFD run / energy removal | Existing hardware stop | Trace actual interruption | E03 | ST2 | HOLD |

## K1

**Spindle run interface**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| K1 interface input | A2 TB2.5(-) / TB2.6(+) ENA | Isolated sensing stage | E05B | R01 | HOLD |
| K1 isolated NO contact | VFD X1 / COM | Verify X1 mode and COM | E05B | R02 | HOLD |

## PUMPS

**Manual pumps**

Both pumps are manual. AC6 and AC7 identify survey paths only. Neither has a Mesa connection.

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| Spindle cooling | Pump supply unknown | Existing manual switch / no Mesa control | E01B | AC6 | HOLD |
| Tool coolant | Pump supply unknown | Manual switch / no Mesa control | E01B | AC7 | HOLD |

## FIELD

**Field contacts and probes**

E06B HOLD. WP500 3 V cell. XPR 1 red COM and 2 black signal to IF12 only. Setter XPR 3 yellow and 4 green to IF13. Park 5 red and 6 black separately for overtravel. TB6.21 is field return only.

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| AURSNICO NC / Y-G / isolated IF13 | Tool setter / A1 TB6.20 IN13 | Trace both sides | E06B | I13 | HOLD |
| E04 drive fault interface | X24B P06 / A1 TB5.1 IN16 | Trace both sides | E03 | I16 | HOLD |
| Healthy auxiliary / status only NO | X24B P02 / A1 TB6.14 IN9 | Trace both sides | E03 | I09 | Proposed |
| No switch fitted | X24A P01 / A1 TB6.1 IN0 | Trace both sides | E06A | I00 | Absent · leave open |
| No switch fitted | X24A P03 / A1 TB6.4 IN2 | Trace both sides | E06A | I02 | Absent · leave open |
| No switch fitted | X24A P05 / A1 TB6.7 IN4 | Trace both sides | E06A | I04 | Absent · leave open |
| No switch fitted | X24A P07 / A1 TB6.10 IN6 | Trace both sides | E06A | I06 | Absent · leave open |
| No switch fitted | X24A P08 / A1 TB6.11 IN7 | Trace both sides | E06A | I07 | Absent · leave open |
| No switch fitted | X24B P01 / A1 TB6.13 IN8 | Trace both sides | E06B | I08 | Absent · leave open |
| Optional ready contact NO | X24B P07 / A1 TB5.2 IN17 | Trace both sides | E03 | I17 | Proposed |
| Prove isolated fault contact | X24B P05 / A1 TB6.22 IN14 | Trace both sides | E05B | I14 | HOLD |
| WP500 NO / 3V cell / isolated IF12 | Work probe / A1 TB6.19 IN12 | Trace both sides | E06B | I12 | HOLD |
| X+ / home NC | X24A P02 / A1 TB6.2 IN1 | Trace both sides | E06A | I01 | Positive limit and home · NC unverified |
| XPR 1 | WP500 red COM | IF12 isolated COM | E06B | I12 | HOLD |
| XPR 2 | WP500 black signal | IF12 sense | E06B | I12 | HOLD |
| XPR 3 | Setter yellow | IF13 measurement A | E06B | I13 | HOLD |
| XPR 4 | Setter green | IF13 measurement B | E06B | I13 | HOLD |
| XPR 5 | Setter red | Park separately / overtravel | E06B | Unassigned | HOLD |
| XPR 6 | Setter black | Park separately / overtravel | E06B | Unassigned | HOLD |
| Y+ / home NC | X24A P04 / A1 TB6.5 IN3 | Trace both sides | E06A | I03 | Positive limit and home · NC unverified |
| Z+ / home NC | X24A P06 / A1 TB6.8 IN5 | Trace both sides | E06A | I05 | Positive limit and home · NC unverified |

## POWER

**Power and bonding**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| EMI1 LOAD L | XAC L00 | Filtered line | E01 | AC0 | HOLD |
| EMI1 LOAD N | XAC N00 | Filtered neutral | E01 | AC0N | HOLD |
| Inlet L | EMI1 LINE L | QF0 DIN main provision / disconnect TBD | E01 | AC1 | HOLD |
| Inlet N | EMI1 LINE N | Neutral / disconnect review | E01 | AC1N | HOLD |
| Inlet PE | XPE 00 | Protective earth entry | E01B | PE1 | HOLD |
| Pump supply unknown | Spindle cooling | Existing manual switch / no Mesa control | E01B | AC6 | HOLD |
| Pump supply unknown | Tool coolant | Manual switch / no Mesa control | E01B | AC7 | HOLD |
| VFD motor PE TBD | Spindle frame PE | Verify motor cable protective conductor | E01B | PE9 | HOLD |
| XAC L01 | PS1 5 L | QF1 DIN breaker / PS1 | E01 | AC4 | HOLD |
| XAC L02 | PS2 5 L | QF2 DIN breaker / PS2 | E01 | AC5 | HOLD |
| XAC L03 | PS3 TB1.3 L | QF3 DIN breaker / PS3 | E01 | AC2 | HOLD |
| XAC L04 | VFD L TBD | QF4 DIN breaker / split feed option | E01 | AC3 | HOLD |
| XAC N01 | PS1 6 N | Matched neutral | E01 | AC4N | HOLD |
| XAC N02 | PS2 6 N | Matched neutral | E01 | AC5N | HOLD |
| XAC N03 | PS3 TB1.2 N | Matched neutral | E01 | AC2N | HOLD |
| XAC N04 | VFD N TBD | Matched neutral | E01 | AC3N | HOLD |
| XPE 01 | EMI1 PE | Bond provision / verify hardware | E01B | PE2 | HOLD |
| XPE 02 | Cabinet bond | Bond provision / verify hardware | E01B | PE3 | HOLD |
| XPE 03 | Door bond | Bond provision / verify hardware | E01B | PE4 | HOLD |
| XPE 04 | Backplate bond | Bond provision / verify hardware | E01B | PE5 | HOLD |
| XPE 05 | PS3 TB1.1 FG | Bond provision / verify hardware | E01B | PE6 | HOLD |
| XPE 06 | VFD PE | Bond provision / verify hardware | E01B | PE7 | HOLD |
| XPE 07 | Machine frame | Bond provision / verify hardware | E01B | PE8 | HOLD |

## STOP

**Stop and reset**

| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |
|---|---|---|---|---|---|
| Existing hardware stop | Axis power / inhibit | Trace actual interruption | E03 | ST1 | HOLD |
| Existing hardware stop | VFD run / energy removal | Trace actual interruption | E03 | ST2 | HOLD |
| Existing reset path | Machine permissive | Check restart prevention | E03 | ST3 | HOLD |

Generated from E07. Run `python docs/hardware/schematics/legend.py --write` after changes, then run `python docs/hardware/schematics/qet/check.py`.
