# Master I/O register · revision A

[Drawing review G and path schedule](schematics/README.md) expand these reservations. I16 appears on E03 with I17 and O05 on E05B alongside spare O04. Sheet IDs here identify functional ownership.

**Proposed reservations only. No wiring released.** Physical positions follow the [7I95T manual, TB3–TB6](https://www.mesanet.com/pdf/parallel/7i95tman.pdf). Firmware roles depend on the [audited candidate](../../PROJECT_PLAN.md#hardware-audit-reconciliation). Verify board revision, firmware readback and all field devices before binding pins. A terminal pair denotes a resource, not a connection instruction.

## Axis switch evidence

The [machine baseline](../machine-baseline.md) records two limit switches per axis on manual page 21. Pages 11, 14–15 and 20 give conflicting input examples. Distinguish switch count from independent input count.

- **I00–I05** represent six limit functions. For planning, assume one shared home and limit signal per axis as in [SIM 8905d4e](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/8905d4e). The three pairs are I00/I01, I02/I03 and I04/I05. Shared feedback alone cannot identify which end tripped. Keep the six input reservations until F06 confirms the installed topology.
- **I06–I08** have no documented dedicated switches. Leave these reservations unassigned. E06A optional home paths and NC labels are placeholders. Do not infer installed contacts or polarity from the drawing.
- **F06 remains open** for the installed switch identities, contact type, grouping and independent input count by axis. Keep live bindings open pending that evidence. Do not transfer simulated positions or speeds to the machine.

## Capacity budget

| Resource | Reserved | Remaining under this proposal |
| --- | --- | --- |
| 7I95T isolated inputs | 17 of 24 including optional sensors | IN15 and IN18–23, subject to common grouping |
| Isolated outputs | 4 of 6 including three conditional drive enables | **O04 and O05 spare**. Review the enable design before adding any load. |
| Routed step generators | 3 of 5 on candidate image | 3 and 4 spare. Position 5 is reserved for PWM and direction. |
| Smart Serial | One channel requested for 7I73 | Channel 0 proposed, channel 1 unallocated in supplied pin report. Verify live enumeration. |
| 7I73 | Three wheel counters, two analog channels, two selector functions | One potential wheel counter. Final digital count depends on switch encoding and mode. |
| Machine encoders | [E04B scale feedback](linear-scales.md) | LSX/LSY/LSZ on TB1 ENC0/1/2 respectively. TB2 ENC3–5 spare. [Raw counts and F09 columns](schematics/legend.md#raw-scale-counts) are independent of panel MPGs. |

### Desk review

Checked the proposed TB3, TB4, TB5 and TB6 positions against the 7I95T manual. Controller connector labels alone cannot confirm firmware routing. The [supplied pin report](firmware.md) confirms candidate routing. Obtain board readback before approval. See [panel contact schedule](panel-bom.md) for P00–P06 and I10–I11. Verify one Smart Serial channel with the panel and PWM operating together. Test [7I73 mode 1](https://www.mesanet.com/pdf/parallel/7i73man.pdf) for encoder plus analog data. Check 8-bit counter deltas at the actual service interval and maximum wheel speed. See the [output decision](bom-loads.md#output-capacity-decision).

## Signal register

Direction is relative to LinuxCNC. Names are proposed logical signals, not driver pin names. SG and PWM entries identify hardware functions. A plus/minus pair has two complementary legs. Match the actual receiving interface before selecting either. All rows start at **proposed**. Optional rows reserve capacity without asserting hardware exists.

| ID | Sheet | Function | Direction | Candidate resource | Signal or role | Required check |
| --- | --- | --- | --- | --- | --- | --- |
| M01 | E04 | X step | OUT | SG0 step TB3.2/3 | x-step | Drive ID, polarity and timing |
| M02 | E04 | X dir | OUT | SG0 dir TB3.4/5 | x-dir | Drive ID, polarity and timing |
| M03 | E04 | Y step | OUT | SG1 step TB3.8/9 | y-step | Drive ID, polarity and timing |
| M04 | E04 | Y dir | OUT | SG1 dir TB3.10/11 | y-dir | Drive ID, polarity and timing |
| M05 | E04 | Z step | OUT | SG2 step TB3.14/15 | z-step | Drive ID, polarity and timing |
| M06 | E04 | Z dir | OUT | SG2 dir TB3.16/17 | z-dir | Drive ID, polarity and timing |
| S01 | E05 | Speed | OUT | PWM0 TB4.8/9 | spindle-pwm | Reference and scaling |
| S02 | E05 | Direction | OUT | PWM0 DIR TB4.10/11 | spindle-dir | Defined forward state |
| I00 | E06 | X LIMIT MIN | IN | IN0 TB6.1 COM 3 | x-limit-min | Trace contact and direction |
| I01 | E06 | X LIMIT MAX | IN | IN1 TB6.2 COM 3 | x-limit-max | Trace contact and direction |
| I02 | E06 | Y LIMIT MIN | IN | IN2 TB6.4 COM 6 | y-limit-min | Trace contact and direction |
| I03 | E06 | Y LIMIT MAX | IN | IN3 TB6.5 COM 6 | y-limit-max | Trace contact and direction |
| I04 | E06 | Z LIMIT MIN | IN | IN4 TB6.7 COM 9 | z-limit-min | Trace contact and direction |
| I05 | E06 | Z LIMIT MAX | IN | IN5 TB6.8 COM 9 | z-limit-max | Trace contact and direction |
| I06 | E06 | X HOME | IN | IN6 TB6.10 COM 12 | x-home | Undocumented separate home. Reserve only |
| I07 | E06 | Y HOME | IN | IN7 TB6.11 COM 12 | y-home | Undocumented separate home. Reserve only |
| I08 | E06 | Z HOME | IN | IN8 TB6.13 COM 15 | z-home | Undocumented separate home. Reserve only |
| I09 | E03 | ESTOP OK | IN | IN9 TB6.14 COM 15 | estop-ok | Monitor only, independent stop |
| I10 | E06 | CYCLE START | IN | IN10 TB6.16 COM 18 | cycle-start | Fresh edge, no restart |
| I11 | E06 | CYCLE PAUSE | IN | IN11 TB6.17 COM 18 | cycle-pause | HAL hold, no resume |
| I12 | E06 | PROBE WORK | IN | IN12 TB6.19 COM 21 | probe-work | Optional, select work only |
| I13 | E06 | PROBE TOOL | IN | IN13 TB6.20 COM 21 | probe-tool | Optional, select tool only |
| I14 | E05 | VFD FAULT | IN | IN14 TB6.22 COM 24 | vfd-fault | Verify fault state |
| I15 | E05 | SPARE | IN | IN15 TB6.23 COM 24 | unassigned | Manual spindle circuit |
| I16 | E04 | DRIVE FAULT | IN | IN16 TB5.1 COM 3 | drive-fault | Optional aggregate status |
| I17 | E03 | MACHINE READY | IN | IN17 TB5.2 COM 3 | machine-ready | Optional permissive status |
| O00 | E05 | SPINDLE ENABLE | OUT | OUT0 TB5.13/14 | spindle-enable | Verify disabled at boot and link loss |
| O01 | E04 | X ENABLE | OUT | OUT1 TB5.15/16 | x-enable | Conditional drive interface |
| O02 | E04 | Y ENABLE | OUT | OUT2 TB5.17/18 | y-enable | Conditional drive interface |
| O03 | E04 | Z ENABLE | OUT | OUT3 TB5.19/20 | z-enable | Conditional, assess Z drop |
| O04 | E05 | SPARE | OUT | OUT4 TB5.21/22 | unassigned | No spindle pump output |
| O05 | E05B | SPARE | OUT | OUT5 TB5.23/24 | unassigned | Manual machining pump |
| P00 | E06 | MPG X | IN | 7I73 ENC0 | mpg-x | Direction and detent count |
| P01 | E06 | MPG Y | IN | 7I73 ENC1 | mpg-y | Direction and detent count |
| P02 | E06 | MPG Z | IN | 7I73 ENC2 | mpg-z | Direction and detent count |
| P03 | E06 | FEED OVERRIDE | IN | 7I73 analog A | feed-override | 100% detent and limits |
| P04 | E06 | SPINDLE OVERRIDE | IN | 7I73 analog B | spindle-override | 100% detent and limits |
| P05 | E06 | RAPID SELECT | IN | 7I73 selector A | rapid-select | Code and invalid positions |
| P06 | E06 | JOG SELECT | IN | 7I73 selector B | jog-select | Scale in both modes |

## Verification and change control

Use the [diagnostic index](schematics/legend.md#diagnostic-index) to find each ID on the actual drawing sheet, including split conductors and shared returns. The [blank conductor worksheet](schematics/conductors.csv) covers drawn segments only. I06–I08 remain reservations even where the drawing shows placeholder conductors. Record absence separately. A shared common does not establish that both contacts exist.

Use the row ID as the test key and cross-reference it on the [cabinet drawings](cabinet-architecture.md). For each row record the following in its field record as evidence becomes available. Unfilled fields mean unknown. Keep reserved and omitted devices explicit.

| ID | Device and terminal | Cable/core | Cabinet terminal | Voltage and common | Active / fault state | Actual HAL pin | Evidence and test result | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M01 | — | — | — | — | — | — | — | Proposed |
| M02 | — | — | — | — | — | — | — | Proposed |
| M03 | — | — | — | — | — | — | — | Proposed |
| M04 | — | — | — | — | — | — | — | Proposed |
| M05 | — | — | — | — | — | — | — | Proposed |
| M06 | — | — | — | — | — | — | — | Proposed |
| S01 | — | — | — | — | — | — | — | Proposed |
| S02 | — | — | — | — | — | — | — | Proposed |
| I00 | — | — | — | — | — | — | — | Proposed |
| I01 | — | — | — | — | — | — | — | Proposed |
| I02 | — | — | — | — | — | — | — | Proposed |
| I03 | — | — | — | — | — | — | — | Proposed |
| I04 | — | — | — | — | — | — | — | Proposed |
| I05 | — | — | — | — | — | — | — | Proposed |
| I06 | — | — | — | — | — | — | — | Proposed |
| I07 | — | — | — | — | — | — | — | Proposed |
| I08 | — | — | — | — | — | — | — | Proposed |
| I09 | — | — | — | — | — | — | — | Proposed |
| I10 | — | — | — | — | — | — | — | Proposed |
| I11 | — | — | — | — | — | — | — | Proposed |
| I12 | — | — | — | — | — | — | — | Proposed |
| I13 | — | — | — | — | — | — | — | Proposed |
| I14 | — | — | — | — | — | — | — | Proposed |
| I15 | — | — | — | — | — | — | — | Proposed |
| I16 | — | — | — | — | — | — | — | Proposed |
| I17 | — | — | — | — | — | — | — | Proposed |
| O00 | — | — | — | — | — | — | — | Proposed |
| O01 | — | — | — | — | — | — | — | Proposed |
| O02 | — | — | — | — | — | — | — | Proposed |
| O03 | — | — | — | — | — | — | — | Proposed |
| O04 | — | — | — | — | — | — | — | Proposed |
| O05 | — | — | — | — | — | — | — | Proposed |
| P00 | — | — | — | — | — | — | — | Proposed |
| P01 | — | — | — | — | — | — | — | Proposed |
| P02 | — | — | — | — | — | — | — | Proposed |
| P03 | — | — | — | — | — | — | — | Proposed |
| P04 | — | — | — | — | — | — | — | Proposed |
| P05 | — | — | — | — | — | — | — | Proposed |
| P06 | — | — | — | — | — | — | — | Proposed |

1. **Trace** with hazardous energy isolated. Identify endpoints, labels and documentation. Paired inputs share a common. Review I08/I09, I12/I13 and I14/I15 in particular for incompatible domains. Reassign as needed.
2. **Review** actual voltage, polarity, protection, current, input filtering, loading and fault response. Confirm every pin against the exact image. Keep the safety circuit independent of software.
3. **Verify** each function with motion inhibited under the approved test procedure. Record date, reviewer, revision and observed normal, fault and recovery states. Signal status does not constitute authorization for motion.
4. **Revise** related sheets, tests and interface records together. No silent ID reuse. Expand multi-contact selectors and any aggregate fault into individual conductors before wiring release.
