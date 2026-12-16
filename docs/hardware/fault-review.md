# P3.3 | Review K fault walkthrough

**Open design review. No fabrication or motion release.** These are acceptance questions for the [drawing set](schematics/README.md), not instructions to induce faults on equipment. Review detection, response and reset independently. A software inhibit, a missing command and an actual stop are three different observations. Neither reset nor restored communication authorizes a restart.

## Evidence to collect

Use the ID below in each private review record. Include drawing revision, software and firmware IDs, initial mode, observation source, event time, first reported fault, commanded response, independently observed final state, retained energy, reset result, attempted replay result, reviewer and open exceptions. Record unknowns explicitly. Use simulation for software faults and an approved independent verification plan for physical claims. For service isolation see the [OSHA hazardous energy standard](https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.147) and the applicable site procedure. A GUI control cannot provide isolation.

For every row compare idle, a pending request and active operation where relevant. Review the event with Start held and again after the condition clears. Require no automatic motion, spindle restart, acceptance of old tool prompts or delayed jog counts. Require a fresh setup check and deliberate command after the applicable recovery evidence below. Preserve the first failure even if later faults obscure it.

## Detection, response and recovery

| ID and boundary | Detection and limits | Response to verify | Evidence before restart review |
| --- | --- | --- | --- |
| J01 · E01/E01B supply loss or return | Identify each source separately, including an independent VFD feed if selected. A dark display gives no information about remaining sources. | Review stop, coast, stored energy and gravity loads under partial and total loss. | Independent source inventory, standstill, startup defaults and fresh references after loss of position. |
| J02 · E02 logic or field branch loss | Distinguish absent A1, missing panel, unavailable field contacts and stale last values. A failed common can affect both inputs. | Verify loss of required status blocks commands. Trace actual inhibit separately for each lost supply. | Branch identity, all mandatory input states and independent verification of unaffected domains. |
| J03 · E03 emergency stop or reset fault | I09 reports an auxiliary contact. ST1–ST3 are unresolved physical paths. | Establish axis and spindle interruption, stopping time and Z retention independently of I09 and the PC. | Verify each reset path including a held reset. Releasing a button must not restore motion. |
| J04 · E02B/E04 drive power or axis fault | Verify actual drive fault availability and polarity. I16 and optional I17 do not prove torque or retention. | Review coordinated stop of all axes and spindle, especially Z under lost torque. | Resolve drive fault, establish position and independently confirm retention. |
| J05 · E04B invalid or reversed feedback | Compare each scale to independent travel. Frozen A/B at rest, disabled drift and common errors can escape software detection. | Verify common inhibit for invalid feedback, following error and excess discrepancy. No pulse-only fallback or automatic catch-up. | Preserve first fault and requalify XYZ signs, scale, reference and position. See monitor table. |
| J06 · E06A overtravel or failed switch | I01/I03/I05 share positive limit and home. No negative switches. A missing transition during referencing needs separate review. | Verify limit response, failed homing and loss of reference. Negative travel requires its own review. | Independent switch state and travel evidence, including recovery with no handwheels. |
| J07 · PC or real-time task failure | A stopped host cannot certify its own shutdown. | Review independent response to task stall, host crash and reboot separately. | Confirm controller and actuator state externally and invalidate prior setup approval. |
| J08 · Ethernet or watchdog failure | Distinguish cable loss, stale board data and watchdog expiry. | Verify board outputs and independent stop response for each failure. No output state inferred from reconnection. | Fresh board identity, encoder references, I/O and status before any command. |
| J09 · GUI stale or lost | Delayed reads can recover. A hard client failure can leave the controller active. | Verify labelled last pose, unavailable diagnostics and no replay. Review independent response to the continuing cycle separately. | Confirm actual program and tool state. Reopen after hard loss and require a new approval. |
| J10 · E06B–F lost panel or invalid selector | Missing counts, invalid detent and lost override source are distinct. Optional panel absence must be configured explicitly. | Reject jog deltas and stale requests. Active-cycle response to override loss needs approval. | Stable selector and overrides, wheel rebasing, button release and fresh edge. |
| J11 · E05 VFD trip or ambiguous spindle state | I14 is provisional. O00, PWM and RPM demand are commands. | Review run removal, coast and feed response. Neither Pause nor zero command proves standstill. | Resolve drive state, cooling, measured standstill and restart settings. |
| J12 · E01B cooling loss | Both pumps remain manual. No flow feedback is credited. | Review operator response for spindle cooling separately from machining coolant interruption. | Independently verify circulation and determine job disposition before resuming. |
| J13 · E06B measuring device failure | [WP500 and setter](measurement-inputs.md) purchased, disabled. A disconnected NO probe can appear clear. An open NC loop can mimic a hit. XPR 5/6 overtravel is unmonitored. | Reject invalid results and preserve prior offsets. | Compare tool and work tables, clear pending measurements and validate the selected device. |
| J14 · manual change interruption | Check requested tool, acknowledgement and current tool independently. | Reject stale confirmation after abort, fault or GUI loss. No Start or Pause acknowledgement. | Reconcile actual tool, table, length compensation, work origin and program revision. |

## Feedback monitor interpretation

The [review component](../../config/review/millguard.comp) holds the first fault. Channel 0 is global and 1–3 denote XYZ. Capture the reason, channel, qualification, enable requests and residuals before teardown. Reload loses this history. A cleared latch after reload cannot establish a valid position.

| Reason | Meaning | Review evidence |
| --- | --- | --- |
| 1 | Qualification lost after arming | External cause and complete requalification. Initial unqualified state simply withholds permit. |
| 2 | Invalid bound or a bound changed after arming | Configuration identity, units and measured acceptance basis. |
| 3 | Nonfinite pulse or encoder sample | Locate the invalid source. Finite frozen data can evade this check. |
| 4 | Travel discrepancy beyond the bound | Compare signed travel from the enable edge through the first disabled sample. |
| 5 | Active amplifier request at initial qualification | Verify initial requests independently. This is distinct from later enable edges. |

[Offline monitor evidence](linear-scales.md), [display recovery](../software-interface.md#full-window-status-recovery) and [spindle review](../spindle-review.md) cover parts of this matrix. None establishes the physical response. The [commissioning checklist](../../commissioning/README.md) remains open until independent review and a numbered release.

## P5.4 button routing 145

[Proposal dd974dd](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/dd974dd32d522a09712c4dfa9e12aca7e99e9cf1) follows wheel proposal 142. Both edit config/sim/mill-panel-sim.hal. **The draft live INI imports this file too.** The live no-panel defaults still disable wheels. Review the live thread order separately, including the additional Mesa read function. No live qualification is implied.

[Isolated HAL fixture](../panel-145-fixture.txt) · [Results and controller runs](../panel-145.txt)

The fixture extracted the cycle-button logic from each branch, supplied synthetic program states and removed HALUI consumers. Seven 350-tick cases each held one button from tick 10 through 219 and changed state or single-block selection at tick 75. Each case used the same 1 ms nominal thread and 30-tick debounce setting. Output durations below are ticks on the signal, not counts of controller actions.

| Press and transition | Before | Proposed |
| --- | --- | --- |
| Start, idle to paused | One request and 65 resume ticks | One request only |
| Start, running to paused | 65 resume ticks | None |
| Start, running to idle | One request | None |
| Start, paused then select step | 35 resume and 65 step ticks | 100 resume only |
| Start, step then deselect step | 35 step and 65 resume ticks | 100 step only |
| Pause, idle to running | 65 hold ticks | None |
| Pause while running | 100 hold ticks | 100 hold ticks |

The proposal routes the debounced edge once and stretches only the selected HALUI output. It keeps the independent idle request counter. These cases do not establish behavior during loss of panel communication, simultaneous conflicting state flags, or a physical contact fault. The physical panel remains unqualified.

## P5.4 cabinet Start recovery 146

[Review c869d8d](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c869d8d8b94c4f1c3531771b085247453d96a620) follows 145 in the shared panel HAL. I10 is a 7I95T cabinet contact. The independent 7I73 supplies wheels and overrides. Panel communication loss and active-cut recovery remain open.

[Isolated fixture](../panel-146-fixture.txt) and [results](../panel-146.txt) use LinuxCNC 2.9.4. Source numbers 0, 1 and 2 interrupt estop-ok-valid, estop-enable and machine-is-on respectively. Each vector reports idle request increments, resume ticks, step ticks and hold ticks. The first vector covers the interruption, forced low input, restored held level and a ten-tick release glitch. The second covers a new press following a sustained release.

All nine baseline combinations generated a request or a resume or step pulse during the first window. These are observed logic outputs, not proof of program execution. Proposal 146 generated zero in every first window and the intended action on each fresh press. The proposed 30 ms release delay matches the nominal debounce interval and still requires physical review. Full controller SIM tests 05, 06, 07, 08, 10 and 24 passed together.

This guard only qualifies new button edges. It cannot retract an issued command, independently prove I10 contact health or detect a false released level that persists beyond the delay with normal status. The tests do not establish actual stopping performance or qualify the shared draft for live use.
