# P7 / Spindle and manual cooling review

## Installed hardware

| Item | Evidence | Remaining uncertainty |
| --- | --- | --- |
| Water-cooled spindle | Jacob transcribed “GDZ-80-2. 2B 110V 400Hz” on 2026-12-15. Normalized model GDZ-80-2.2B. | No motor current, speed, pole count or reverse rating supplied. |
| VFD | [Model](hardware/photos/vfd/model-and-power.jpeg), [angled plate](hardware/photos/vfd/angled-rating-plate.jpeg) and [second view](hardware/photos/vfd/label-behind-drivers.jpeg) identify MK100-1S2.2G-DK, 2.2 kW. Input appears single-phase AC 100–110 V, 20 A, 50/60 Hz. Output marked three-phase. | Partial obstruction across output ratings. Verify the exact variant's permitted mains range and output capability. The input current is not a breaker selection. |

The 400 Hz marking belongs to the spindle. It does not establish a configured maximum speed. The [HY table](https://www.nvcnc.net/wp-content/uploads/2021/06/HY-Spindle-motor.pdf) lists a 220 V version under the same model code. Do not transfer its current or speed to this 110 V unit.

F05 still needs the stored drive settings for command source, frequency scaling, terminal roles, restart and fault behavior. Neither label establishes an M4 command path. E05B R03 and R04 remain unconnected. Keep the proposed 120 V feed on hold pending [supply review](hardware/schematics/power.md).

**Why M4 is held.** In the [reviewed HAL](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/06cd0a2/config/live/hm2-7i95t.hal#L198-L211), both directions produce the same PWM magnitude through `speed-out-abs`. Reverse inhibits readiness and forward is required. Removing the software block alone would leave the drive without a direction command. Revisit M4 once the spindle and tooling permit reverse, the actual VFD terminal assignments and wiring support it, and a supervised direction and stop-before-reversal check is documented. The placard already identifies the drive. No repeat identification needed.

[Proposal 38](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/219e56d9fb93943e90aa3f5c6a1b06d0efb204cf) stops the simulated spindle on M6, including reselection. When confirmation is required, the mock defers compensation, manual coolant prompts and remaining block actions until confirmation. Abort discards them. Six regressions reproduced before the change. All 548 standalone backend and logic tests passed afterward. Combined tree 7c3fbc5b matched 467 files and passed 608 focused Windows offline tests and 28 CAM subset scans. Native behavior remains unverified.

[Proposal 39](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/87b8c1e947ed0293efdf5ca9227c83b61eab99c9) follows 38. Zero feed and soft-limit faults left the idle mock displaying 500 RPM. A missing tool left the manual flood prompt active. The mock now clears spindle direction, motion and both manual prompts while preserving the fault reason. Three cases failed before the fix. Afterward 551 standalone tests passed. Combined tree 57d9dcef matched 468 files and passed 611 focused Windows offline tests plus 28 CAM scans. No live backend changes.

**Design evidence only.** Both pumps are manual. No automatic cooling request, flow confirmation or speed sensor is assigned. Keep P7.3 open for supervised observation after P6 and separate approval.

## Command versus evidence

The LIVE review draft through proposal 67 separates three software observations. All three measured columns remain unknown. A Mesa trip or missing trip status suppresses these readings.

| Row | Read-only source | Interpretation |
| --- | --- | --- |
| S01 | `spindle-speed` | Absolute RPM demand at the PWM input. A value can exist while enable is inhibited. |
| S02 | `spindle-forward` and `spindle-reverse` | Requested direction only. Both high reports conflicting requests. Neither establishes the electrical DIR state. |
| O00 | `spindle-run-enable` and `spindle-on` | Gated command. A request with the gate low displays “off (inhibited)”. |

For example, a REV request and inhibited O00 can coexist. E05A proposes a DIR conductor to the converter. E05B leaves R03 and R04 unconnected and the proposed R02 run contact on hold. Actual rotation, standstill and cooling require separate evidence.

1. Record the programmed S value and direction or the manual request. Record P04 requested and applied override separately. Do not apply the multiplier again to an already adjusted value.
2. At [GUI a536b67](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/a536b67), the mock derives commanded RPM from its request and applied override. LiveBackend copies the controller spindle speed field into spindle_rpm_cmd. Check controller conventions and override scaling independently in SIM. Neither path supplies independent shaft speed.
3. [Register](hardware/io-register.md) S01 reserves PWM0. S02 reserves direction and O00 converter enable. The proposed [E05 paths](hardware/schematics/connections.md) lead through SPINX1A to the drive reference and command interface. Verify the actual firmware, polarity, drive configuration, reference range and direction independently before interpreting any observed output.
4. I14 is a proposed VFD fault indication. Absence of a fault does not establish speed, standstill, cooling or even an enabled drive. Record actual speed only with independent measurement and traceable units. Keep an unavailable measurement blank.

## Forward-only software review

At 3bc1e62 the program subset excluded M4 but Manual offered REV, the direct command accepted reverse, and a guided restart could reconstruct M4. [LinuxCNC's M-code reference](https://linuxcnc.org/docs/2.9/html/gcode/m-code.html) defines M4 as counterclockwise. Even a zero speed request can leave the direction selected.

[Proposal 37e3e5b](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/37e3e5b) removes REV and rejects reverse before manual dispatch. It screens literal manual entry, mock program Start and both sides of the resume point. It rejects indirect commands, expressions, tapping and unreviewed M codes on those paths. The program subset separately rejects fractional M codes, nonfinite words and negative speeds. File preview remains available. Both pump requests remain prompts.

Nineteen initial cases failed on the prior GUI. The revised branch passed 395 Windows offline tests across backend, logic, manual state, help, main window, run and resume. The fake binding tests check that refused requests send no mode change or spindle command. No operating speed range was approved.

**A rejected reverse request leaves the previous command in effect.** In [isolated LinuxCNC SIM 194](sim-spindle-194.txt), a direct reverse request, `S1200 M04` and `M 0 4` were each rejected with the spindle command off and again during a simulated forward command. Each rejection matched the command log. The interpreter remained idle in manual mode at every observation. Independent HAL reads of `spindle.0.on`, `.forward` and `.reverse` remained low when off and showed on and forward during the forward trial. A separate stop cleared all three. These samples establish controller state at the observation points only. They cannot establish physical standstill.

This proposal does not constrain external clients, remapped codes or a caller bypassing the GUI program gate. Verify the controller profile separately. The actual output selection and drive direction remain open.

## Expected state review

| Event | Software and operator review | Evidence still required |
| --- | --- | --- |
| Startup or reconnect | No automatic start or replay. Treat stale commands as unknown. | Observe initial control state and independent drive status |
| Start requested | Require approved setup, confirmed manual spindle cooling and a deliberate qualified command. | Compare request, override, controller command, PWM, analog reference and independent speed |
| Program pause or step wait | Do not infer spindle stop. Retain manual cooling responsibility. | Record actual spindle command and response through pause and resume |
| Stop or abort | Record command removal separately from actual coast and standstill. | Independent observation and approved cooling procedure |
| Spindle cooling lost or uncertain | Treat as an operator intervention requiring the approved stop procedure. No automatic detection is credited. | Resolve cause and verify cooling before any restart decision |
| Machining coolant request | A program prompt conveys intent only. Operator controls the separate pump. | Verify both pump outputs remain unassigned and no displayed running indication is inferred |
| VFD trip or broken status link | Suspend operation and escalate. Do not infer a cleared fault from a reconnect. | Verify fault mapping, independent response and reset behavior |
| Restart | Require a new reviewed decision after fault resolution and setup verification. | Demonstrate no spontaneous restart across reset, reconnect or power return |

## Evidence record

For each event record revision, mode, timestamp, requested RPM, applied override, commanded RPM and direction, S01/S02/O00 observations, analog reference with units, I14 state, independently measured RPM and method, both manual cooling observations, discrepancies and reviewer. Mark unavailable values explicitly. Do not fill physical fields from SIM.

The [Run display change](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/compare/a536b67...5591cc8) labels commanded RPM and hides stale or disconnected readings. Ten offscreen tests passed. The status ribbon has a separate display path. Check both in SIM, including link loss and recovery.
