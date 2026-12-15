# ChinaCNCzone 3040 | Mach3 to LinuxCNC

**Planning only · 14 December 2026 · Next action: capture the working machine and recovery evidence (P0).**

The target is a repeatable three-axis mill using the purchased Mesa 7I95T and SPINX1A, with a familiar Industry CAM operator interface. Retain serviceable hardware wherever compatibility and safe operation can be demonstrated. First prove the machine with a stock display. Then qualify the custom display against that baseline.

## Evidence and decisions

| Status | What the project can rely on | What remains open |
| --- | --- | --- |
| Owner confirmed | Both Mesa boards were purchased. The project covers X, Y and Z. | Receipt, board revisions, firmware and installed condition. |
| Photographed | [Controller and axis terminals](docs/hardware/photos/controller/axis-terminals.jpeg), [three drivers and switch banks](docs/hardware/photos/steppers/driver-dip-switches.jpeg), [driver labels](docs/hardware/photos/steppers/driver-labels.jpeg) and [one FY56EL300B-8P motor](docs/hardware/photos/steppers/fy56el300b-8p-nameplate.png). | Driver-to-axis order, switch interpretation, other motor ratings and actual feedback. The A terminal alone does not establish a fourth installed axis. |
| Photographed | The [MK100 series label](docs/hardware/photos/vfd/model-and-power.jpeg) reads 2.2 kW. [Wiring](docs/hardware/photos/vfd/control-and-power-wiring.jpeg) and [terminal detail](docs/hardware/photos/vfd/terminal-labels.jpeg) show existing conductors and a jumper. | Confirm complete variant, parameter set, source/sink convention, command range and permitted spindle direction. Wire color alone cannot establish function. |
| OEM examples | The [manual transcription](docs/3040-mach3-oem-manual.md) describes separate spindle and tool coolant pumps. Pages 11, 14–15 and 20 disagree on home/limit functions. | Trace each circuit. The 320 steps/unit, 1000.2 units/min, 400 units/s² and PWM screenshot values are examples only. Mach3 logical pins have no direct Mesa equivalent. |
| Proposed | Dedicated Ethernet from LinuxCNC to the 7I95T, three step/direction channels and hardware PWM to the SPINX1A for VFD speed. | Prove simultaneous firmware resources, electrical compatibility, safe stop behavior and machine accuracy before release. |

Use the [complete photo index](docs/hardware/photos/README.md), [baseline](docs/machine-baseline.md) and [source inventory](docs/source-inventory.md) together. The repository contains a transcription and inventory. The original DOCX, vendor ZIP and live machine backup are separate evidence. No physical test is credited by this plan.

## Industry CAM reuse contract

Reference [Industry CAM Engine at ff97050](https://github.com/jacob-cnc/Industry-CAM-Engine/tree/ff97050f57cd532e6461fd790b5679ba55b200d2). The names below are proposed future files. Use **industry-mill** as the machine stem so the two installations cannot be confused. Keep the donor unchanged. Record source revision, dependencies, redistribution rights, local changes and parity tests for each adopted module before publishing code.

| Donor pattern | Mill decision | Proof of fit |
| --- | --- | --- |
| industry-cam.ini, industry-cam.hal | industry-mill.ini and industry-mill.hal at configuration root. Preserve the numbered HAL sections, physical map header and separation of parameters from signal routing. | Trace each joint to a physical drive. Verify XYZ units, signs and travel independently. |
| industry-cam-commissioning.ini | industry-mill-commissioning.ini uses AXIS and the same reviewed core HAL as production. The donor commissioning INI loads industry-cam.hal despite the separate commissioning HAL file. | Compare effective load lists and machine parameters. Keep one authoritative motion map. Document any test-only overlay. |
| custom.hal, postgui.hal, tool.tbl | Keep custom.hal for reviewed accessories and tool.tbl for mill tools. Omit postgui.hal unless a tested loader needs it. It is inactive in the donor. | Prove startup order and pin ownership. Never depend on the GUI to establish a safe state. |
| Lowercase hyphenated HAL nets | Preserve x-pos-cmd, x-pos-fb and x-enable patterns for x/y/z. Use descriptive spindle and coolant names, document units, source and consumers. Keep Python modules in snake_case. | One writer per signal. Distinguish step-generator position from measured travel and commanded RPM from measured speed. |
| display_gui.sh, launch_gui.sh, gui/main_window.py | Keep the display launcher. Replace the donor smart launcher’s automatic mode selection with explicit live and offline choices. Reuse PyQt5, PyQtGraph, gui/colors.py, shared fields, dialogs, status bar and tab layout after dependency checks. | Resolve paths on the target PC. Confirm display scaling, keyboard focus, unit labels and visible LIVE/OFFLINE state. |
| hal/interface.py, factory.py, live_backend.py, mock_backend.py under hal/ | Preserve HALBackend and polling boundary. Extend state and commands to XYZ. Require explicit simulation selection. A failed live connection must lock commands and report loss. | Run identical state tests on mocks and a LinuxCNC simulator. No silent live-to-mock fallback or replay after reconnect. |
| gui/manual/, gui/commissioning/, Tools, Run, Edit, Help | Adapt DRO, offsets, tool length, preview, HAL monitor and plots. Start diagnostics read-only. Keep familiar navigation and error reporting. | Compare XYZ, work/machine coordinates, active tool and faults with AXIS. Check Y travel, Z clearance and G17 preview. |
| Regression corpus, session notes and risk register | Retain repeatable fixtures, dated decisions and risk ownership. Use this repository's agent-sync notes for continuity. | Link each test result to the exact mill revision and operating mode. |

**Rebuild for this machine.** Exclude 7I96S/7I85S pin names, lathe IP and paths, X/Z joint order, compound slide and MPG routing, vernier loops, encoder/PID gains, radius/diameter transforms, turning cycles and lathe tooling. Defer conversational milling CAM until the controller accepts independently validated mill programs. Reuse editor and rendering infrastructure only after removing turning assumptions.

## Execution rules

Each phase depends on the previous accepted phase unless listed otherwise. Offline design can proceed in parallel. Physical work cannot skip a prerequisite. Check a box only with a dated evidence link, reviewer, revision and measured result where applicable. Keep sensitive backups private. Track physical sign-offs in the [commissioning checklist](commissioning/README.md). A failed test blocks dependent work until documented correction and retest.

### P0 Preserve a recoverable baseline

**Requires** owner access to the working installation. **Deliverable** private recovery bundle and a sanitized manifest.

- [ ] Capture the active XML, plugin versions, macros, screens, offsets, tool table, VFD settings, machine units and known-good part program. Distinguish installed files from vendor examples.
- [ ] Record existing faults, travel, backlash, repeatability and reference-part results where safe. Photograph missing labels and cable endpoints before disassembly.
- [ ] **Accept** when a second copy passes checksum and restore checks, rollback steps identify every displaced connection, and unavailable baseline measurements are explicitly marked.

### P1 Qualify existing hardware

**Requires** P0. **Deliverable** per-axis inventory, retain/adapt/replace decisions and a costed exceptions list.

- [ ] Match drivers, switch banks and motors to X/Y/Z. Confirm current ratings, pulse timing, input thresholds, screw lead, transmission ratio, supply capacity and Z holding behavior.
- [ ] Trace home, limits, probe, stop, pumps, VFD and protective earth with hazardous energy isolated. Record terminal IDs, contact states and documentation for each exact variant.
- [ ] **Accept** when each retained device has supporting ratings and a compatible interface or a documented adapter. Resolve safety-critical unknowns before design approval. Reconcile any parallel hardware audit with the photos.

### P2 Prove the LinuxCNC host and Mesa resource budget

**Requires** P1 interface needs. **Deliverable** host report, firmware manifest and proposed I/O allocation.

- [ ] Record PC, LinuxCNC, real-time kernel, NIC and Mesa versions. Test latency and dedicated Ethernet under representative display, disk and network load with motion inhibited.
- [ ] Compare the [7I95T manual](https://www.mesanet.com/pdf/parallel/7i95tman.pdf), exact firmware pinout and board readback. Identify three step generators, PWM, enable, direction and field I/O together. Check expansion connector levels and buffering against the [SPINX1A manual](https://www.mesanet.com/pdf/adapter/spinx1aman.pdf).
- [ ] **Accept** when a named compatible image and pin report agree, all functions fit without conflicts, and a documented stress run meets the chosen servo deadline with zero communication errors. If PWM is missing, review alternate supported firmware or hardware before any flash or wiring commitment.

### P3 Review electrical design and fault behavior

**Requires** P1–P2. **Deliverable** reviewed schematic, terminal schedule, power budget and fault matrix.

- [ ] Map device → terminal → Mesa pin → HAL signal, including polarity, voltage, isolation, supply domain, normal state, fault state and spare channels. Address VFD noise, shielding, bonding, protection and cable routing.
- [ ] Have a qualified reviewer assess independent E-stop, drive/spindle inhibit, stored energy, Z drop, cooling loss, unexpected restart and stop versus coast. Define responses to PC, GUI, network, watchdog and power failures.
- [ ] **Accept** when the reviewer approves the design and isolated test sequence, every hazard has a verification method, and reset alone cannot initiate motion. Software status indicators cannot substitute for independent protection.

### P4 Specify and simulate the mill configuration

**Requires** P3 design. **Deliverable** future commissioning profile, signal dictionary, simulator and regression fixtures.

- [ ] Define XYZ joint order, units, homing order, limits, tool changes, offsets, supported G-code and start/reset states. Calculate steps per mm from motor steps per revolution × microsteps × motor revolutions per screw revolution ÷ screw lead in mm. Compare required pulse rate at maximum feed with driver and board limits.
- [ ] Test startup, shutdown, invalid inputs, homing transitions, feed hold, abort, stale data and restart in simulation. Use simple line, XY arc, multi-depth pocket and tool-length fixtures with known extents.
- [ ] **Accept** when the simulated profile loads without missing pins or duplicate writers, fixture endpoints and units match independent calculations, and no test requires live hardware. Simulation cannot close physical checks.

### P5 Verify cabinet integration without motion

**Requires** P3 approval and P4 simulation. **Deliverable** as-built map and signed point-by-point test record.

- [ ] Preserve rollback labels. Have qualified personnel verify wiring, grounding, supplies and isolation before controlled testing. Keep axis and spindle energy inhibited during logic checks.
- [ ] Exercise each input and observe each output with safe test loads. Check independent inhibit, E-stop, reset, boot, communication loss, stuck inputs and return of power against the fault matrix.
- [ ] **Accept** when actual polarities match the map, every fault reaches its specified state and restoration cannot cause automatic restart. Stop for unexplained or intermittent transitions.

### P6 Qualify motion, homing and limits in AXIS

**Requires** P5. **Deliverable** signed per-axis calibration and travel records.

- [ ] Establish clearance and Z restraint needs before enabling motion. With the spindle inhibited, qualify one axis at a time at reduced speed. Verify direction, commanded versus indicated displacement and stopping margin.
- [ ] Confirm physical switch behavior before automatic homing. Establish safe homing order, pull-off and soft limits within measured travel. Test probe polarity and repeatability if fitted.
- [ ] **Accept** when each axis passes the agreed error budget over short and long moves in both directions, repeated homes meet the recorded tolerance and limit tests stop before mechanical interference. Record conservative speed and acceleration limits.

### P7 Qualify the spindle and auxiliaries

**Requires** P6 and approved spindle test procedure. **Deliverable** command/voltage/RPM table and interlock report.

- [ ] Confirm VFD command source, allowed range, direction policy and cooling requirements. Verify SPINX1A scaling and disabled output independently before permitting rotation. Keep reverse unavailable unless explicitly approved.
- [ ] Distinguish spindle cooling from cutting coolant. Verify circulation, loss-of-flow response and VFD faults. Compare commanded speed to independent tachometer readings at approved low, middle and high points.
- [ ] **Accept** when speed error and stop time meet predetermined limits, faults inhibit restart and VFD operation causes no false inputs, lost motion or Ethernet faults. Do not present a speed command as measured feedback.

### P8 Qualify the Industry Mill GUI

**Requires** P4 for offline work and P7 for live comparison. **Deliverable** reviewed reuse manifest, operator display and AXIS fallback procedure.

- [ ] Port the shell and backend contract first, then read-only status, diagnostics and preview. Add operator commands individually after interlock tests. Choose the physical jog controls before enabling manual movement.
- [ ] Exercise mock, simulator and live modes separately. Test focus loss, stale status, disconnect, duplicate input, unit switching, tool offsets, pause/resume and abort. Compare the same fixture in AXIS and the custom display.
- [ ] **Accept** when both displays agree on coordinates, tools and execution results, offline mode cannot command hardware, failed live sessions remain visibly unavailable, and the fallback launches without changing calibration.

### P9 Demonstrate precision and reliability

**Requires** P8 and owner-approved tolerances. **Deliverable** measurement report, reference program and exception log.

- [ ] Before testing, specify allowable error in mm, homing spread, backlash, squareness, spindle speed error, duty cycle and test duration. Base targets on intended parts, baseline performance and instrument uncertainty.
- [ ] Proposed minimum sample: five home cycles and five approaches from each direction at near, middle and far travel per axis. Record raw readings, maximum absolute error, spread and reversal error. Compare cold and warm results.
- [ ] Check tram, runout and XY squareness. Prove program clearance by simulation and controlled air cut before machining a reference piece with a pocket, bore and hole pattern. Inspect size, depth, circularity and spacing independently.
- [ ] **Accept** when all agreed limits pass, repeated jobs show no unexplained drift or lost position, and the representative endurance run has zero unexpected motion, missed deadlines or communication faults. Preserve failed results and retests.

### P10 Release and maintain

**Requires** P9. **Deliverable** reproducible release, recovery guide and operator checklist.

- [ ] Archive the reviewed configuration, firmware identification, dependency versions, wiring revision, calibration, tool data, fault tests and known limitations. Separate private machine backups from public documentation.
- [ ] Demonstrate recovery on a spare or isolated installation. Record startup, shutdown, emergency response, inspection intervals and when recalibration is required.
- [ ] **Accept** when the owner signs off the evidence, a clean restore passes regression checks and the released revision is identifiable. Reopen affected phases after hardware, firmware or control changes.

## Decisions still needed

| Due | Question | Evidence or decision owner |
| --- | --- | --- |
| P0 | What parts, tolerances, native units and working envelope define success? | Owner supplies a representative job and acceptance limits. |
| P1 | Which drives and switches are installed per axis? Is there a probe, brake or real feedback? | Machine inspection, datasheets and continuity records. |
| P2 | Which host, firmware image and physical output support simultaneous XYZ and PWM? | Integrator records stress results and actual pin report. |
| P3 | Which stop behavior, cooling supervision and restart conditions are required? | Owner and electrical reviewer sign the fault matrix. |
| P4 | Can the GUI modules be redistributed, and which Python/Qt versions work on the target? | Maintainer records provenance and an offline compatibility test. |
| P8 | Which pendant, jog controls, tool-change workflow and display resolution will be used? | Operator approves a mock workflow before live commands. |

**Expansion after release.** Track remaining step generators, encoder channels, field I/O, connector conflicts, supply headroom and enclosure space. Consider a rotary axis, MPG, tool setter, spindle feedback or conversational milling separately. Each addition needs a resource review, defined fault behavior and regression tests before activation.
