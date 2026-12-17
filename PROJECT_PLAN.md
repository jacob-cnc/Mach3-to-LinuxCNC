# ChinaCNCzone 3040 | Mach3 to LinuxCNC

**Engineering review · 16 December 2026 UTC.** M1 passed in simulation per [Claude’s handoff](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/6cf42d6/agent-sync/claude-gui.md). [Current status](STATUS.md) separates adopted code from pending proposals. Next hardware milestone is M2, filling the inhibited candidate from survey evidence. P0 baseline recovery and physical phase approvals remain open.

The target is a repeatable three-axis mill using the purchased Mesa 7I95T and SPINX1A, with a familiar Industry CAM operator interface. Retain serviceable hardware wherever compatibility and safe operation can be demonstrated. Commission through the custom GUI from the outset. Use the same interface in mock, LinuxCNC simulation and live modes. No stock GUI compatibility requirement.

## Evidence and decisions

| Status | What the project can rely on | What remains open |
| --- | --- | --- |
| Owner confirmed | Both Mesa boards were purchased. The project covers X, Y and Z. | Receipt, board revisions, firmware and installed condition. |
| Photographed | [Controller and axis terminals](docs/hardware/photos/controller/axis-terminals.jpeg), [three drivers and switch banks](docs/hardware/photos/steppers/driver-dip-switches.jpeg), [driver labels](docs/hardware/photos/steppers/driver-labels.jpeg) and [one FY56EL300B-8P motor](docs/hardware/photos/steppers/fy56el300b-8p-nameplate.png). | Driver-to-axis order, switch interpretation, other motor ratings and actual feedback. The A terminal alone does not establish a fourth installed axis. |
| Photographed | The [MK100-1S2.2G-DK label](docs/hardware/photos/vfd/model-and-power.jpeg) reads 2.2 kW. [Wiring](docs/hardware/photos/vfd/control-and-power-wiring.jpeg) and [terminal detail](docs/hardware/photos/vfd/terminal-labels.jpeg) show existing conductors and a jumper. | Confirm parameter set, source/sink convention, command range and permitted spindle direction. Wire color alone cannot establish function. |
| OEM examples | The [manual transcription](docs/3040-mach3-oem-manual.md) describes separate spindle and tool coolant pumps. Pages 11, 14–15 and 20 disagree on home/limit functions. | Trace each circuit. The 320 steps/unit, 1000.2 units/min, 400 units/s² and PWM screenshot values are examples only. Mach3 logical pins have no direct Mesa equivalent. |
| Proposed | Dedicated Ethernet from LinuxCNC to the 7I95T, three step/direction channels and hardware PWM to the SPINX1A for VFD speed. | Prove simultaneous firmware resources, electrical compatibility, safe stop behavior and machine accuracy before release. |

Use the [complete photo index](docs/hardware/photos/README.md), [baseline](docs/machine-baseline.md) and [source inventory](docs/source-inventory.md) together. The repository contains a transcription and inventory. The original DOCX, vendor ZIP and live machine backup are separate evidence. No physical test is credited by this plan.

## Hardware audit reconciliation

Reviewed Claude's [audit at 75ea663](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/75ea663dee80a10348de431bc1f4a71f80808e74/docs/hardware/compatibility-audit.md) and [handoff](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/75ea663dee80a10348de431bc1f4a71f80808e74/agent-sync/claude-hardware-audit.md). Both were based on the repository before the plan was added. This review supersedes conflicting recommendations for the mill. It does not approve wiring, hardware purchases or parameter changes.

**Architecture retained.** Use the purchased 7I95T and SPINX1A. The [older branch decision](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/ea7aee63042fcc9fa3b6c32d33f34783c779f56e/decisions/ADR-001-motion-controller.md) selected 7I96S + 7I85S. That decision is superseded. Review its GUI and simulation work separately before reuse. Exclude its I/O budget and machine map.

| Gate | Finding and disposition | Evidence required to close |
| --- | --- | --- |
| P0 · VFD | [F05 nameplates](docs/spindle-review.md#installed-hardware) identify MK100-1S2.2G-DK, 2.2 kW and water-cooled GDZ-80-2.2B, 110 V, 400 Hz. | Preserve drive parameters. Verify permitted supply range, output ratings, motor current, poles, speed limits, direction, AI1 and X1 configuration. The motor label supersedes the previous unmarked report. |
| P1 · Drives | Labels suggest FYDM504T-YHY. The DIP banks differ. Base-model pulse limits, drive enable behavior and phase-current tables remain provisional. | Match all three drives to axes, document each bank, motor, lead, ratio, available enable contacts, switch topology and actual electrical limits. |
| P1 · Power | The 7I95T and SPINX1A need regulated 5 V. A missing supply cannot be inferred from the photos. A separate 24 V supply is conditional. | Inventory rails, loads, isolation and spare capacity. Size for all loads and margin before buying supplies. Verify jumper functions against the board revision before using expansion power. |
| P2 · Firmware | The [owner-supplied pin report](docs/hardware/firmware.md) confirms two serial channels, five routed step generators plus one PWM/direction pair in 7i95t_1pwmd.bin from the [7I95T archive](https://www.mesanet.com/software/parallel/7i95t.zip). XYZ would leave two routed spares. Six declared generators do not mean six available outputs. | Archive the matching .pin file and verify board identity, installed image, readback and actual routing. Use T-series firmware only. TB4 8/9 and 10/11 are complementary pairs. Verify polarity, loading and common reference before assigning signals. |
| P3 · Spindle enable | PWM and direction leave active-low ENABLE unresolved. Reserve an independently controlled output. Reject permanently asserted enable. | Compare an isolated output with a conditioned GPIO. Verify bias, leakage and disabled state during boot, watchdog, disconnect and power sequencing. Retain independent hardware stopping. |
| P3 · VFD interface | The SPINX1A uses an external reference. The audit estimates 3 mA from a nominal 10 mA reference budget. This is separate from the digital run circuit. | Account for any existing potentiometer and verify analog loading. The [SPINX1A manual](https://www.mesanet.com/pdf/adapter/spinx1aman.pdf) gives 50 mA in prose and 10 mA in its table. The estimated run load is already about 10 mA. Require demonstrated margin or a rated interface before approving direct switching. |
| P5/P7 · Direction | Forward-only is the proposed initial scope. Ignoring DIR can select the wrong isolated output even when reverse is unused. | Owner confirms direction needs. Verify the selected run output, defined DIR state, disabled reference, cooling fault and restart behavior with motion inhibited before rotation. |

**Correction to audit §5.** At 1.8° per full step, 16× microstepping and 1:1 transmission, 200 × 16 = 3,200 pulses/rev. At 4 mm/rev this gives 800 pulses/mm. At 3,000 mm/min the demand is 40,000 pulses/s, one fifth of the audit's 200,000. These are illustrative figures. Recalculate P4 from measured mechanics and confirmed drive specifications before selecting microstepping.

## Industry CAM reuse contract

Reference [Industry CAM Engine at ff97050](https://github.com/jacob-cnc/Industry-CAM-Engine/tree/ff97050f57cd532e6461fd790b5679ba55b200d2). The names below are proposed future files. Use **industry-mill** as the machine stem so the two installations cannot be confused. Keep the donor unchanged. Record source revision, dependencies, redistribution rights, local changes and parity tests for each adopted module before publishing code.

| Donor pattern | Mill decision | Proof of fit |
| --- | --- | --- |
| industry-cam.ini, industry-cam.hal | industry-mill.ini and industry-mill.hal at configuration root. Preserve the numbered HAL sections, physical map header and separation of parameters from signal routing. | Trace each joint to a physical drive. Verify XYZ units, signs and travel independently. |
| industry-cam-commissioning.ini | industry-mill-commissioning.ini uses the custom display and the same reviewed core HAL as production. The donor commissioning INI loads industry-cam.hal despite the separate commissioning HAL file. | Compare effective load lists and machine parameters. Keep one authoritative motion map. Document any test-only overlay. |
| custom.hal, postgui.hal, tool.tbl | Keep custom.hal for reviewed accessories and tool.tbl for mill tools. Omit postgui.hal unless a tested loader needs it. It is inactive in the donor. | Prove startup order and pin ownership. Never depend on the GUI to establish a safe state. |
| Lowercase hyphenated HAL nets | Preserve x-pos-cmd, x-pos-fb and x-enable patterns for x/y/z. Use descriptive spindle and coolant names, document units, source and consumers. Keep Python modules in snake_case. | One writer per signal. Distinguish step-generator position from measured travel and commanded RPM from measured speed. |
| display_gui.sh, launch_gui.sh, gui/main_window.py | Keep the display launcher. Replace the donor smart launcher’s automatic mode selection with explicit live and offline choices. Reuse PyQt5, PyQtGraph, gui/colors.py, shared fields, dialogs, status bar and tab layout after dependency checks. | Resolve paths on the target PC. Confirm display scaling, keyboard focus, unit labels and visible LIVE/OFFLINE state. |
| hal/interface.py, factory.py, live_backend.py, mock_backend.py under hal/ | Preserve HALBackend and polling boundary. Extend state and commands to XYZ. Require explicit simulation selection. A failed live connection must lock commands and report loss. | Run identical state tests on mocks and a LinuxCNC simulator. No silent live-to-mock fallback or replay after reconnect. |
| gui/manual/, gui/commissioning/, Tools, Run, Edit, Help | Adapt DRO, offsets, tool length, preview, HAL monitor and plots. Start diagnostics read-only. Keep familiar navigation and error reporting. | Compare XYZ, work/machine coordinates, active tool and faults against independent LinuxCNC status and HAL observations. Check Y travel, Z clearance and G17 preview. |
| Regression corpus, session notes and risk register | Retain repeatable fixtures, dated decisions and risk ownership. Use this repository's agent-sync notes for continuity. | Link each test result to the exact mill revision and operating mode. |

**Rebuild for this machine.** Exclude 7I96S/7I85S pin names, lathe IP and paths, X/Z joint order, compound slide and MPG routing, vernier loops, encoder/PID gains, radius/diameter transforms, turning cycles and lathe tooling. Use existing open-source programming software. Building a conversational milling engine from scratch is out of scope. Reuse editor and rendering infrastructure only after removing turning assumptions.

## Integration roadmap

**Definition of done.** An operator can start from a cold machine, establish a reference, set work and tool offsets, preview and run a qualified milling job, recover from an interruption and shut down safely. A maintainer can trace each function from the cabinet to LinuxCNC, reproduce the software installation and restore the last accepted release.

| Workstream | Design | Build and prove | Release evidence |
| --- | --- | --- | --- |
| Machine and cabinet | P0–P1 inventory → P2 I/O budget → P3 drawing review | P5 point checks → P6 axes → P7 spindle and pumps | As-built drawings, terminal list and fault tests |
| Software | P0 operator needs → P4 interfaces and simulation | P5–P7 custom GUI commissioning → P8 full workflow qualification | Versioned profiles, fixtures and comparison results |
| Production workflow | P0 reference job → P4 program and tool conventions | P8 operator walkthrough → P9 measured part and endurance run | P10 release, training and recovery record |

**Parallel work.** During inventory, review existing code, prepare a mock operator workflow and draft drawing sheets with unresolved fields. Freeze the physical map only after P2–P3. Rejoin at P5 with the reviewed drawings, configuration revision and offline test report. A working simulator does not authorize motion.

### Runtime compatibility

Use the [lathe-matched dependency baseline](runtime/README.md) across mock, simulation and live development. Isolate installations and verify shared versions before merging the GUI. Keep system LinuxCNC and Qt bindings intact.

### Codebase architecture

Start with the [existing mill prototype](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/ea7aee63042fcc9fa3b6c32d33f34783c779f56e). Review candidate files individually. Preserve Industry CAM conventions where they fit. The following layout is proposed for future work on main.

| Area | Responsibility and boundary |
| --- | --- |
| config/ | Keep industry-mill.ini, industry-mill-commissioning.ini and a simulation profile together. The live profiles share industry-mill.hal and the same hardware map. Simulation loads a substitute hardware layer and cannot open Mesa hardware. |
| Real-time HAL | Keep common mill logic separate from board pin bindings. Document load order, thread order and signal ownership. Keep timing, limits and scale in one authoritative configuration. No GUI dependency for motion inhibition. |
| machine/ | Prefer the prototype's package name for the donor hal/ backend pattern. Keep interface.py, factory.py, mock_backend.py and live_backend.py. Use one interface for state, command requests, acknowledgement, timeout and faults. Avoid two parallel backend packages. |
| gui/ | Reuse the shell, unit display, Manual tab and components after review. Add Run, Tools, Edit, Setup and diagnostics in testable increments. Read state through machine/ and keep physical pin names out of widgets. |
| Program handling | Separate file import, modal interpretation, preview and job validation from execution. Keep CAM dependencies outside the machine runtime. A geometry preview cannot authorize machine movement. |
| tests/ and commissioning/ | Separate pure logic, mock GUI, LinuxCNC simulation and attended machine tests. Automated builds run without physical outputs. Save test evidence against hardware and software revisions. |
| docs/ and agent-sync/ | Store decision records, interface definitions, drawing sources, exported PDFs and sanitized test results. Use handoffs for work status and links to authoritative records. |

### Programming and G-code editing

**Requirements.** Retain a G-code editor in the control GUI regardless of the CAM choice. If programming is separate, require a G-code editor in the programming environment too. A read-only preview or postprocessor template editor does not satisfy this requirement.

**Open decision.** Evaluate standalone CAM with a file handoff first because it lets the controller run independently of CAM updates. Compare that workflow against integrating an existing open-source programming component. No application or integration model has been selected. Keep motion authority exclusively in LinuxCNC and the control interface.

| Research candidate | Question to test |
| --- | --- |
| FreeCAD CAM | How well does the CAD-to-toolpath workflow handle revisions, postprocessing and editing exported code? |
| PureCutCNC | Can the reference part be programmed, posted and edited efficiently in the intended shop environment? |
| PyCAM | Does its workflow cover the required milling operations, file formats and target platform? |

These are research leads, without a ranking. Check maintenance, license, offline operation, installation effort, LinuxCNC output, tool numbering, inch/metric handling, workflow speed and editor availability. Record native editing separately from an integrated companion editor. If a companion is needed, demonstrate it in the programming workflow and obtain owner acceptance before selection.

**Editor reuse.** Evaluate Industry CAM's gui/edit_tab.py for syntax highlighting, line numbers, find/replace and current-line indication. Add mill-specific checks for open, edit, undo, Save As, reload and preview. Keep display units independent of literal G-code. An edit must invalidate the previous preview and approval. Never replace the running program automatically.

**File handoff.** Keep the CAM source, posted output and operator edits as separate revisions. Identify the job, units, stock origin, tool list and postprocessor version. Review differences after regeneration so local fixes cannot disappear silently. Load a reviewed copy explicitly, then verify the actual edited file in LinuxCNC simulation before machine acceptance.

### Inch and metric behavior

**Owner decision:** Start each GUI session in inches. Offer an always-visible IN/MM selector using the Industry CAM UnitState pattern already present in the mill prototype. Use inches internally for linear quantities in the backend, live profiles and simulator. Keep the original units on source records.

- **Machine units.** Set [LINEAR_UNITS](https://linuxcnc.org/docs/stable/html/config/ini-config.html) to inch. Store distances in inches, scale in pulses/inch, velocity in in/s and acceleration in in/s². Identify feed per minute separately. Preserve degrees, RPM, time and percentages.
- **Operator units.** Convert once at the UI boundary using exactly 25.4 mm/in. Apply the mode to DROs, offsets, tools, probe results, jog distances, linear feeds, plots, preview extents and editable dimensions. Keep full precision internally. Resolve unfinished edits before switching modes.
- **Program units.** Show active [G20/G21](https://linuxcnc.org/docs/stable/html/gcode/g-code.html) separately from display mode. Toggling the display must never issue a command, rewrite code or change interpreter state. Preserve literal MDI input. Convert GUI-generated moves to the interpreter's active units. Flag programs with ambiguous initial units before execution.
- **Acceptance fixture.** Compare G20 and G21 jobs in both display modes. A 1.000 in move and a 25.400 mm move must have identical physical endpoints. A 10 in/min linear feed must display as 254 mm/min. Verify repeated toggles, negative offsets, tool persistence, mixed-unit blocks, restart defaults and zero extra motion commands.

### Fixed operator panel

Use the [electrical BOM and pin schedule](docs/hardware/panel-bom.md). The owner handles physical panel and cabinet construction. Use Mean Well DIN rail supplies for new power requirements. Axis identification is deferred pending owner tracing.


Use the spare [Mesa 7I73](https://www.mesanet.com/pdf/parallel/7i73man.pdf) on the mill. Leave the production lathe unchanged. Build a wired panel within easy reach of the work area. No wireless pendant. Mock up the wheel spacing, hand clearance, button reach and sightline to the tool before cutting the faceplate.

| Control | Required behavior |
| --- | --- |
| Green Cycle Start | Follow the [lathe behavior](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050f57cd532e6461fd790b5679ba55b200d2/industry-cam.hal#L254-L288). A fresh press while idle requests a GUI-validated start from line one. Resume an eligible pause or advance one block in single-block mode. Ignore while running, faulted or awaiting an unmet prerequisite. |
| Red Cycle Pause | HAL feed hold independent of GUI polling. No toggle to resume. Separate from abort and independent E-stop. Document spindle behavior during hold. |
| Three MPGs | Permanent X, Y and Z assignments, one wheel per axis. Verify direction and counts per physical detent. Permit jogging only in eligible manual states. |
| Incremental / Velocity | One visible software selector for all wheels. The same physical detented knob stays active in both modes. No confirmation dialogs for knob or display changes. |
| Overrides | Prototype absolute feed and spindle knobs with tactile 100% detents and a stepped rapid selector. Show actual applied values. Decide ranges, filtering and limits after ergonomic and spindle tests. |

**Jog behavior.** In Incremental mode the knob selects physical travel per detent. In [LinuxCNC velocity mode](https://linuxcnc.org/docs/stable/html/man/man9/motion.9.html) it sets wheel sensitivity. Turning faster requests faster travel within axis limits. When the wheel stops, the axis decelerates without finishing unused counts. This is not a constant-speed command. Use the same physical knob position when changing modes. Specify the response at each detent before live testing.

**Units change labels only.** For example, 0.001 in per detent displays as 0.0254 mm per detent. Never substitute a rounded metric increment. Keep the physical scale, mode, count history and speed response unchanged through IN/MM toggles. Apply mode changes at rest without a prompt. Indicate a pending change while moving. Prevent count replay or a jump after a mode change, panel reconnect or jog re-enable.

### Probing and tool height

Provision both devices in the initial cabinet design. Installation is optional for first cuts. Target the first upgrade window after successful manual cuts, or qualify earlier if hardware is available. Manual work and tool offsets must remain usable with either device absent.

Use [Probe Basic's workflow guide](https://github.com/kcjengr/probe_basic/blob/8fc1c41a224697a473fbd8df7bc63766e8e6e03f/docs_src/source/probing.rst) and [mill subroutines](https://github.com/kcjengr/probe_basic/tree/8fc1c41a224697a473fbd8df7bc63766e8e6e03f/configs/machine_setup_files/subroutines) as references. Evaluate the calibration, edge, corner, round-feature and tool_touch_off routines individually. Check GPLv3 obligations, parameter dependencies, coordinate assumptions and unit conversions before adapting code. Keep the custom GUI.

- [ ] **PR1** [Purchased WP500 and AURSNICO setter, E06B K](docs/hardware/measurement-inputs.md). Reserve distinct input channels, connectors, cable routing and diagnostic indicators. Define which device can drive motion.probe-input during each cycle. Reject ambiguous, unexpected or already-active signals.
- [ ] **PR2** Workpiece probe — calibrate effective tip size and length against known references. Start with single-edge and Z surface measurements, then corners and bore/boss centers. Show measured coordinates separately from the proposed work offset.
- [ ] **PR3** Tool height setter — choose fixed or removable mounting, verify travel clearance and establish a reference height. Measure tool length relative to that datum. Verify tool identity, compensation and persistence without overwriting work zero.
- [ ] **PR4** Simulate pre-trigger, missed contact, failure to release, abort and wrong-device cases. Require bounded travel, verified clearance, stopped spindle and no offset write on failure. Test inch and metric display parity.
  - [LinuxCNC SIM 119](docs/sim-probe-119.txt) passed cases 31 and 36 with the two-pass guard. [Abort](docs/sim-probe-117.txt) ran on 117. [Offline Z display parity](docs/gui-integration.md#review-120-probe-display-parity) passed. Physical standstill and fixture clearance remain unverified.
  - [I13 LinuxCNC SIM 192](docs/sim-setter-192.txt) passed early contact, held contact and retrigger during return in G20 and G21. All six rejected measurement, retained G54 and T1 length and restored units. Held contact returned to machine Z0 with a release fault. A retrigger stopped short of Z0. Never infer clearance from a failed cycle.
  - [Proposal 203](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f44b94a94645df825def24fd86a9de7733fa5017) rejects retained probe coordinates when the [LinuxCNC error channel](https://linuxcnc.org/docs/2.9/html/config/python-interface.html) reports NML_ERROR or OPERATOR_ERROR during the cycle. Three offline injections reproduced the original defect. [Controller regression](docs/sim-probe-203.txt) covered work and setter cycles, including interrupted returns.
  - [Proposal 204](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c90aa8d7a0b144606aca178fddb483cbb3983da9) rejects measurements after a timer gap or slow status read. Link loss fails the pending request with motion state unknown. [LinuxCNC SIM 205](docs/sim-probe-205.txt) verified rejection after a GUI polling gap and successful explicit retry. Slow reads and disconnects were injected only in offline tests.
- [ ] **PR5** Prove each device independently on a known artifact. Record repeated results against agreed tolerances and recheck the work datum after changing tools. Keep unqualified functions unavailable.

### Mesa allocation worksheet

Revision A is in the [master I/O register](docs/hardware/io-register.md). Use its IDs for drawings and simulation fixtures. The [cabinet concept](docs/hardware/cabinet-architecture.md) maps the proposed functions to E00–E07. Field verification remains open.

**Planning reservations only.** The audit's candidate image is the starting point. Actual connector pins, polarity and available functions require the matching firmware report and board review. Do not derive wiring from resource numbers.

| Function | Proposed reservation | Decision before assignment |
| --- | --- | --- |
| X / Y / Z | Step generators 0 / 1 / 2 respectively | Match each physical drive, joint, common, pulse edge and timing. Keep 3 and 4 unassigned pending firmware confirmation. |
| Speed and direction | PWM 0 and associated direction at the former step/dir 5 position | Confirm complementary outputs, logic reference, polarity and defined direction at zero speed. Do not count channel 5 as a spare. |
| SPINX1A enable | One independently controlled output or reviewed interface | Prove disabled behavior through startup, power sequencing and loss of communication. |
| Home and travel limits | I01, I03 and I05 each serve positive limit and home. No negative switches | Verify polarity, commons and trip locations. Resolve [negative travel exposure](docs/hardware/cabinet-architecture.md#negative-travel). |
| Stop, fault and readiness | Reserve monitored inputs for the independent stop circuit, drive/VFD faults and cooling status where available | Identify actual contacts and missing sensors. Record what software can observe separately from what independently removes a hazard. |
| Auxiliary controls | Both pumps manual. O04, O05 and I15 are spare | Confirm load interfaces, sequencing, manual overrides and available output count before assigning optional functions. |
| Fixed panel | Reserve one compatible Smart Serial channel for the 7I73, three MPG channels and knob inputs. Prefer two isolated 7I95T inputs for Start and Pause. | Verify firmware support, cable power budget, mode, encoder levels, count rate and simultaneous analog availability. Verify panel loss cannot generate motion. |
| Probe and setter | Two separate field input reservations | Confirm voltage, polarity, shielding and fault detection for each selected device. |
| MVP feedback and reserve | Use TB1 for XYZ scales and reserve TB2 for future feedback | Show remaining compatible resources by type after mandatory allocations. Reserve cabinet space and supply capacity too. |

**Feedback staging.** [XYZ linear scale feedback](docs/hardware/linear-scales.md) is part of the MVP. Verify each scale independently before closing a LinuxCNC position loop around each velocity-mode step generator. Keep corrected motion inhibited until direction, travel, stop behavior and following-error protection qualify. No baseline cut before feedback acceptance.

The pin register should contain one row per signal with **function ID, device terminal, cable/core, cabinet terminal, Mesa connector/pin, firmware function, electrical domain, direction, active state, safe state, HAL net, test ID and verification status**. Record unavailable signals explicitly. Reconcile reserved, assigned and spare counts for every resource class.

Example trace for a proposed X home function: X home contact → cable and terminal IDs pending → Mesa input pending → x-home → joint home input → diagnostics indicator → test for normal, actuated and broken-wire states. The register, drawing and test sheet must use the same ID.

### Control cabinet drawing set

Maintain separate as-found, proposed and verified as-built revisions. Each sheet needs a revision, device tags, wire numbers, terminal references and cross-sheet destinations.

| Sheet | Scope | Review result |
| --- | --- | --- |
| E00 | Drawing index, symbols, cabinet layout, DIN rail and duct space, airflow, cable entry and service access | Components fit and can be serviced. |
| E01 | Incoming supply, isolation, protection, protective earth, bonding and distribution | Qualified reviewer confirms ratings against actual equipment and site supply. |
| E02 | DC rails, supply load schedule, returns, isolation boundaries, branch protection and spare capacity | Every load has a verified source and return. |
| E03 | Independent emergency stop, inhibit, reset, feedback, Z restraint and fault response | Each hazardous state has a defined response and test. |
| E04 | 7I95T, Ethernet, axis drives, motor connectors, shields and enable circuits | Each axis matches the pin register and drive record. |
| E05 | SPINX1A, VFD, spindle, speed reference, run contacts and cooling permissives | Analog reference, logic and power circuits remain distinguishable. |
| E06 | Home/limit contacts, operator panel, pumps, fixed 7I73 panel, probe and setter connectors and spare cable routes | Field devices can be traced from both ends. |
| E07 | Terminal strips, cable schedule, connector views, bill of materials and spares | Each conductor and purchased item is accounted for. |

## Execution rules

Each phase depends on the previous accepted phase unless listed otherwise. Offline design can proceed in parallel. Physical work cannot skip a prerequisite. Check a box only with a dated evidence link, reviewer, revision and measured result where applicable. Keep sensitive backups private. Track physical sign-offs in the [commissioning checklist](commissioning/README.md). A failed test blocks dependent work until documented correction and retest.

### P0 Preserve a recoverable baseline

**Requires** owner access to the as-found mill and its records. **Deliverable** private recovery bundle and a sanitized manifest.

- [ ] **P0.1** Define the first production job, stock, tooling, workholding, clearance and the dimensions that decide pass or fail.
- [x] **P0.2** Record cold-start, referencing, touch-off, tool change, pause and shutdown workflows. Identify operator controls that must survive the conversion. [Offline record](docs/operator-workflow.md#controls-to-preserve)
- [ ] **P0.3** Agree on rollback triggers, downtime window and who can release the machine.

- [ ] Preserve VFD settings, original connections and available mill-specific control records. The local Mach3 installation never commissioned this mill. Exclude it from recovery evidence. Mark unavailable records explicitly and keep vendor examples separate.
- [ ] Record existing faults, travel, backlash, repeatability and reference-part results where safe. Photograph missing labels and cable endpoints before disassembly.
- [ ] **Accept** when a second copy passes checksum and restore checks, rollback steps identify every displaced connection, and unavailable baseline measurements are explicitly marked.

### P1 Qualify existing hardware

**Requires** P0. **Deliverable** per-axis inventory, retain/adapt/replace decisions and a [costed exceptions list](docs/hardware/bom-loads.md#p1-exceptions-and-costs).

- [ ] **P1.1** Assign permanent equipment IDs and classify each item as retain, adapt, replace or investigate.
- [ ] **P1.2** Build a cable endpoint list and record enclosure dimensions, mounting space, connector access and cooling paths.
- [ ] **P1.3** Compare baseline performance to the reference job. Separate mechanical repairs from controls work.

- [ ] Match drivers, switch banks and motors to X/Y/Z. Confirm current ratings, pulse timing, input thresholds, screw lead, transmission ratio, supply capacity and Z holding behavior.
- [ ] Trace home, limits, probe, stop, pumps, VFD and protective earth with hazardous energy isolated. Record terminal IDs, contact states and documentation for each exact variant.
- [ ] **Accept** when each retained device has supporting ratings and a compatible interface or a documented adapter. Resolve safety-critical unknowns before design approval. Close the P1 items in the [audit review](#hardware-audit-reconciliation).

### P2 Prove the LinuxCNC host and Mesa resource budget

**Requires** P1 interface needs. **Deliverable** [host report](docs/hardware/host-review.md), [firmware manifest](docs/hardware/firmware.md) and [proposed I/O allocation](docs/hardware/io-register.md).

- [ ] **P2.1** Qualify the selected [controller stack](commissioning/pc/runtime-deps.md) on Debian 13 (Trixie), PREEMPT_RT, LinuxCNC 2.9.10, system Python 3.13 and PyQt5. Record NIC identity, network layout, backup image and recovery method. [Trial 209c](runtime/README.md#configured-bookworm-guest-209) passed Debian 12.15 runtime setup with configured LinuxCNC 2.9.6 in an isolated guest.
- [ ] **P2.2** Populate the [Mesa worksheet](#mesa-allocation-worksheet) from actual hardware reports. Count shared functions once and flag conflicting reservations.
- [ ] **P2.3** Review [peak pulse demand, servo timing and remaining capacity](docs/hardware/axis-review.md#p23-closed-loop-capacity) with all mandatory channels enabled.

- [ ] Record PC, LinuxCNC, real-time kernel, NIC and Mesa versions. Test latency and dedicated Ethernet under representative display, disk and network load with motion inhibited.
- [ ] Compare the [7I95T manual](https://www.mesanet.com/pdf/parallel/7i95tman.pdf), exact firmware pinout and board readback. Identify three step generators, PWM, enable, direction and field I/O together. Check expansion connector levels and buffering against the [SPINX1A manual](https://www.mesanet.com/pdf/adapter/spinx1aman.pdf).
- [ ] **Accept** when a named compatible image and pin report agree, all functions fit without conflicts, and a documented stress run meets the chosen servo deadline with zero communication errors. If PWM is missing, review alternate supported firmware or hardware before any flash or wiring commitment.

### P3 Review electrical design and fault behavior

**Requires** P1–P2. **Deliverable** reviewed schematic, terminal schedule, power budget and fault matrix.

- [x] **P3.1** Draft the [drawing set](#control-cabinet-drawing-set) from the inventory. Identify [reused wiring, new circuits and items to remove](docs/hardware/schematics/README.md#p31-migration-worksheet).
- [ ] **P3.2** Reconcile the [terminal schedule, pin register and bill of materials](docs/hardware/schematics/README.md#p32-wire-ends-and-access). Include connectors, enclosure space, labeling and test access.
- [ ] **P3.3** Walk through [each fault](docs/hardware/fault-review.md) from detection to stop, reset and deliberate restart. Release a numbered drawing revision before fabrication.

- [ ] Map device → terminal → Mesa pin → HAL signal, including polarity, voltage, isolation, supply domain, normal state, fault state and spare channels. Address VFD noise, shielding, bonding, protection and cable routing.
- [ ] Have a qualified reviewer assess independent E-stop, drive/spindle inhibit, stored energy, Z drop, cooling loss, unexpected restart and stop versus coast. Define responses to PC, GUI, network, watchdog and power failures.
- [ ] **Accept** when the reviewer approves the design and isolated test sequence, every hazard has a verification method, and reset alone cannot initiate motion. Software status indicators cannot substitute for independent protection.

### P4 Specify and simulate the mill configuration

The [dated review](docs/p4-review.md) covers independent specification, implementation and offline verification tasks. Phase acceptance still depends on P3, native simulation evidence and the open items below.

**Requires** P3 design. **Deliverable** future commissioning profile, signal dictionary, simulator and regression fixtures.

- [x] **[P4.1](docs/p4-review.md#p41)** Compare the prototype with Industry CAM. Record which files to adopt, adapt or discard, including launcher behavior and dependencies.
- [x] **[P4.2](docs/p4-review.md#p42)** Define the [software boundaries](#codebase-architecture), joint and signal dictionary, backend state model and allowed commands by machine state.
- [x] **[P4.3](docs/p4-review.md#p43)** Separate simulator and live hardware bindings. Specify exactly which INI, HAL, tool data and launcher each mode loads.
- [x] **[P4.4](docs/p4-review.md#p44)** Implement the [unit contract](#inch-and-metric-behavior) in future fixtures first. Test display conversions independently of interpreter mode.
- [x] **[P4.5](docs/p4-review.md#p45)** Define automated checks for duplicate pins, missing signals, conflicting profiles, stale data and GUI attempts to command an unavailable machine.
- [x] **P4.6** Compare at least three open-source options using the [common pocket, drilled pattern and contour](docs/cam/README.md). Record limitations, editor support and sample output. Recommend standalone or integrated programming in a decision record.
- [x] **P4.7** Review the [proposed LinuxCNC program subset and file handoff](docs/program-handoff.md). Test G20/G21, arcs, tool changes, origin, clearance and unsupported commands in simulation. [Standalone interpreter](docs/program-handoff.md#standalone-linuxcnc-interpreter-run-109) covered terminal arcs and a retract beyond limits. [Controller SIM](docs/gui-integration.md#trial-111-portable-runner) checked all four retained revisions. [Full cycles and rejection cases](docs/program-handoff.md#full-sim-cycles-112) passed in SIM only.
- [x] **P4.8** Deliver the minimum commissioning GUI before P5 with connection state, fault and I/O diagnostics, mode, DRO, jog controls and command lockouts. Keep HAL inspection available independently. Exercise panel events in simulation. [SIM acceptance](docs/software-interface.md#controller-sim-acceptance-on-16-december-2026) covers the reviewed GUI. P5 physical checks remain open.
  - For Preview 94 run `python tools/diagnostic_timeline.py --feedback <file.json>` to compare the previous and current XYZ readings in inches around each status change. Null means unavailable. The previous poll can differ from the previous logged change. This view omits command text and warns if no readings exist. Use the default view for commands.
  - Review a Preview 81 Diagnostics export locally with `python tools/diagnostic_timeline.py <file.json>`. The output interleaves observations with commands and controller messages by displayed row count. Exit 1 flags omitted history or absent status observations. Exit 2 indicates unreadable data or invalid ordering. Keep private logs local. A displayed acceptance does not prove execution or establish which request caused a later message.

- [ ] Define XYZ joint order, units, homing order, limits, tool changes, offsets, supported G-code and start/reset states. Calculate pulses per inch from motor steps per revolution × microsteps × motor revolutions per screw revolution ÷ screw lead in inches. Convert metric leads to inches once. Compare required pulse rate at maximum feed with driver and board limits.
- [x] Test startup, shutdown, invalid inputs, homing transitions, feed hold, abort, stale data and restart in simulation. Use simple line, XY arc, multi-depth pocket and tool-length fixtures with known extents.
  - [Multi-depth pocket SIM evidence](docs/cam/README.md#full-controller-cycles-184) covers both source drawings in G20 and G21. The four archived edit2.ngc hashes match the four cycle logs. Pocket plunges use −0.125 and −0.150 in or −3.175 and −3.809999 mm. The second metric depth differs from the inch conversion by 0.000001 mm. These are commanded depths. The logs record final endpoints only.
- [x] **Accept** when the simulated profile loads without missing pins or duplicate writers, fixture endpoints and units match independent calculations, and no test requires live hardware. Simulation cannot close physical checks. [Recorded SIM acceptance and independent endpoint calculations](docs/p4-review.md#simulation-acceptance-202).

### P5 Verify cabinet integration without motion

**Requires** P3 approval and P4 simulation. **Deliverable** as-built map and signed point-by-point test record.

- [ ] **P5.1** Stage cabinet work by circuit group. Record deviations on drawings and label both ends before retiring old connections.
- [ ] **P5.2** Reconcile every physical point against the register, LinuxCNC diagnostics and expected state. Record discrepancies by signal ID.
- [ ] **P5.3** Close drawing corrections and obtain a separate release for first motion. For the initial no-panel profile, resolve recovery from a made limit before first motion. There is no wheel, keyboard or on-screen jog path. Require a reviewed recovery method or defer that stage until the panel is qualified.
- [ ] **P5.4** With motion inhibited, verify button edges, wheel assignment, knob scaling, loss of panel communications and recovery. Held buttons must not restart a job.

- [ ] Preserve rollback labels. Have qualified personnel verify wiring, grounding, supplies and isolation before controlled testing. Keep axis and spindle energy inhibited during logic checks.
- [ ] Exercise each input and observe each output with safe test loads. Check independent inhibit, E-stop, reset, boot, communication loss, stuck inputs and return of power against the fault matrix.
- [ ] **Accept** when actual polarities match the map, every fault reaches its specified state and restoration cannot cause automatic restart. Stop for unexplained or intermittent transitions.

### P6 Qualify motion, homing and limits with the custom GUI

**Requires** P5. **Deliverable** signed per-axis calibration and travel records.

- [ ] **P6.1** Complete the [axis sheet](docs/hardware/axis-review.md) for X, Y and Z covering physical direction, joint number, scale, maximum feed and measured usable stroke.
  - [Isolated XYZ PID model](docs/hardware/linear-scales.md#closed-loop-model-in-linuxcnc-294) passed position correction, command reversal and a latched Z discrepancy. The [5 µm model](docs/hardware/linear-scales.md#discrete-5-µm-scale-model) also showed direction-dependent residual error despite stable readings. Physical axis qualification remains open.
- [ ] **P6.2** Verify machine coordinates, work offsets and jog increments in each display mode. Record clearance for tools and fixtures.
- [ ] **P6.3** Qualify coordinated XY and XYZ moves in free space after individual axes pass. Compare endpoints and following errors.
- [ ] **P6.4** Verify all three wheels in both modes at each knob position. Switch IN/MM mid-jog in simulation and confirm identical motion traces. Check stop response and no deferred movement before live acceptance. [Isolated SIM 144](docs/hardware/axis-review.md#p64-isolated-axes-144) matched all recorded XYZ command traces on the proposed schedule. Live acceptance remains open.

- [ ] Establish clearance and Z restraint needs before enabling motion. With the spindle inhibited, qualify one axis at a time at reduced speed. Verify direction, commanded versus indicated displacement and stopping margin.
- [ ] Confirm physical switch behavior before automatic homing. Establish safe homing order, pull-off and soft limits within measured travel. If either measuring device is fitted, complete its separate qualification before use.
- [ ] **Accept** when each axis passes the agreed error budget over short and long moves in both directions, repeated homes meet the recorded tolerance and limit tests stop before mechanical interference. Record conservative speed and acceleration limits.

### P7 Qualify the spindle and auxiliaries

**Requires** P6 and approved spindle test procedure. **Deliverable** command/voltage/RPM table and interlock report.

- [x] **P7.1** Document the [command chain](docs/spindle-review.md) from requested RPM through PWM and analog reference to actual spindle response. Record whether speed is measured or inferred.
- [x] **P7.2** Create a [state table](docs/spindle-review.md#expected-state-review) for spindle start, stop, program pause, cooling loss, VFD trip and restart. Confirm tool coolant remains a separate function.
- [ ] **P7.3** Verify the complete spindle and coolant sequence through the custom controls against HAL status and observed machine response.

- [ ] Confirm VFD command source, allowed range, direction policy and cooling requirements. Verify SPINX1A scaling and disabled output independently before permitting rotation. Keep reverse unavailable unless explicitly approved.
- [ ] Distinguish spindle cooling from cutting coolant. Verify circulation, loss-of-flow response and VFD faults. Compare commanded speed to independent tachometer readings at approved low, middle and high points.
- [ ] **Accept** when speed error and stop time meet predetermined limits, faults inhibit restart and VFD operation causes no false inputs, lost motion or Ethernet faults. Do not present a speed command as measured feedback.

### P8 Qualify the complete operator workflow

**Requires** P4 for offline work and P7 for full workflow tests. **Deliverable** [reviewed reuse manifest](docs/reuse-review.md), [operator workflow report](docs/operator-workflow.md) and [independent diagnostic procedure](docs/operator-workflow.md#independent-diagnostic-procedure).

- [x] **P8.1** Review [existing Manual tab behavior](docs/manual-states.md) and reusable tests. Specify enabled controls for offline, unhomed, ready, running, paused and faulted states.
- [x] **P8.2** Build the operator sequence around homing, work origin, tool table, length compensation, manual tool changes and safe cancellation. [Guide](docs/offline-setup.md)
- [x] **P8.3** Qualify file loading, modal state, coordinate overlays, preview extents, current line, overrides and program completion. [Run display in SIM](docs/gui-integration.md#review-116-run-units-and-motion-line), [checked extents](docs/gui-integration.md#trial-111-portable-runner) and [completed cycles](docs/program-handoff.md#full-sim-cycles-112) cover software behavior. Physical qualification remains open.
- [ ] **P8.4** Run the same inch and metric fixture in both display units through simulation and live operation. Check that toggles preserve offsets, jog intent and machine state.
  - [SIM display results](docs/sim-panel-113.txt) cover paused and resumed readings plus both fixture endpoints in work and machine frames. Live evidence remains open.
- [x] **P8.5** Validate persistent settings, readable fault messages, event logs and recovery after display failure. [Offline restart evidence](docs/offline-recovery.md#p85-restart-evidence), [SIM display recovery](docs/gui-integration.md#review-110-start-pose) and [controller restart on 2.9.6](docs/offline-recovery.md#bookworm-controller-restart-212) cover software behavior. Physical qualification remains separate.
- [x] **P8.6** Demonstrate editing in the control GUI and, if separate, in the programming environment. Verify explicit reload, changed-file warnings and protection of the active job. [Offline record](docs/operator-workflow.md#review-79-editor-and-panel-evidence)
- [x] **P8.7** Test idle start, pause, resume, single block, fault, stale GUI and reconnect against the lathe behavior table. Verify manual setup with both probing devices absent. [Offline record](docs/operator-workflow.md#review-79-editor-and-panel-evidence)

- [ ] Port the shell and backend contract first, then read-only status, diagnostics and preview. Add operator commands individually after interlock tests. Verify the fixed panel before enabling manual movement.
- [ ] Exercise mock, simulator and live modes separately. Test focus loss, stale status, disconnect, duplicate input, unit switching, tool offsets, pause/resume and abort. Compare GUI state with LinuxCNC status and measured results.
- [ ] **Accept** when the GUI agrees with independent checks of coordinates, tools and execution results, offline mode cannot command hardware, failed live sessions remain visibly unavailable, and restart requires deliberate re-enabling without changing calibration.

#### P8 investigations requested with GUI batch 1

Coordinate with Claude before implementation. These proposals do not gate the commissioning MVP.

- [x] **P8.I1** Compare selectable XY, XZ and YZ position views with an isometric view using the same XYZ trace. Label coordinates, units and projection. Check offset and display-unit changes without altering machine state. [Offline comparison 168](docs/hardware/linear-scales.md#xyz-path-168).
- [x] **P8.I2** Investigate a read-only Diagnostics waveform viewer for the closed-loop steppers. Compare timestamped command, linear feedback, step estimate and following error in one motor coordinate frame. Identify available PID signals, sample rate, dropouts and export format. Keep gain editing out of this investigation. [Recorded model and viewer](docs/hardware/linear-scales.md#p8i2-feedback-viewer-167) available for GUI review. [Optional Diagnostics launcher](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f31c98f) adopted in 3da5608. Live acquisition remains separate.
- [x] **P8.I3** Investigate compound MPG as a wishlist item. Define intended axis combinations and selection, count scaling, travel bounds and cancellation on stale data. Keep independent XYZ wheels as the default. No motion bindings without owner agreement and separate simulation. [Design comparison and cancellation rules](docs/hardware/panel-bom.md#p8i3-compound-handwheel-investigation).

### P9 Demonstrate precision and reliability

**Requires** P8 and owner-approved tolerances. **Deliverable** [measurement report and exception log](docs/measurement-record.md) plus a reference program.

- [ ] **P9.1** Rehearse a complete shift from cold start through setup, inspection and shutdown. Include a controlled interruption and documented recovery. [Interrupted SIM demo and shutdown](docs/measurement-record.md#p91-interrupted-sim-shift-187) completed. Physical inspection remains open. [Restored Debian shift 213](docs/manifest-213.md#restored-debian-shift) covers software interruption and shutdown. Physical inspection remains open.
- [ ] **P9.2** Compare preview, commanded path, indicated motion and part measurements. Separate geometry, tooling, workholding and control errors.
  - [Plate preview comparison](docs/cam/README.md#p92-preview-and-interpreter) covers 524 interpreter endpoints and identifies two origin-dependent approach lines per file. Indicated motion and physical inspection remain open.
- [ ] **P9.3** Repeat the reference job after a restart and compare against the same acceptance limits.
- [ ] **P9.4** Run the reference job from CAM source through export, an operator edit, regenerated output, revision comparison and final simulation. Confirm the reviewed revision matches the job selected for execution.
  - [Four edited comparison plate cycles](docs/cam/README.md#full-controller-cycles-184) matched the reviewed program bytes through manual idle.
  - [Controller restart trial](docs/cam/README.md#linuxcnc-restart-and-cam-identity) confirmed the selected metric comparison plate, tools and G54 across two SIM sessions. The owner reference job remains open.
  - In proposal 85, use Run > Copy SHA-256 and compare all 64 digits with the reviewed export. Record the load number from the tooltip. Copy resume SHA-256 identifies the generated restart file even while the original listing is visible. Record it separately. Resolve discrepancies before proceeding. The digest describes bytes at load time and cannot establish current integrity or interpreter approval.

- [ ] Before testing, specify allowable error in inches with a metric equivalent, homing spread, backlash, squareness, spindle speed error, duty cycle and test duration. Base targets on intended parts, baseline performance and instrument uncertainty.
- [ ] Proposed minimum sample: five home cycles and five approaches from each direction at near, middle and far travel per axis. Record raw readings, maximum absolute error, spread and reversal error. Compare cold and warm results.
- [ ] Check tram, runout and XY squareness. Prove program clearance by simulation and controlled air cut before machining a reference piece with a pocket, bore and hole pattern. Inspect size, depth, circularity and spacing independently.
- [ ] **Accept** when all agreed limits pass, repeated jobs show no unexplained drift or lost position, and the representative endurance run has zero unexpected motion, missed deadlines or communication faults. Preserve failed results and retests.

### P10 Release and maintain

**Requires** P9. **Deliverable** [release inventory](docs/release-inventory.md), [recovery guide](docs/offline-recovery.md) and [operator and maintenance checklist](docs/maintenance-guide.md).

- [ ] **P10.1** Build a release manifest linking drawings, pin table, firmware, software revision, approved parameters, tests and known limitations. [Review 228 manifest](docs/manifest-228.md#p101-controlled-files) pins the integrated SIM sources and candidate hardware files. Approval records remain open.
- [x] **P10.2** Prepare operator and maintenance guides covering normal operation, escalation, service access, backups and recovery. [Guide](docs/maintenance-guide.md)
- [x] **P10.3** Record change ownership and a retest matrix for firmware, electrical, motion, UI and tooling changes. [Guide](docs/release-inventory.md#p103-change-ownership-and-retest)

- [ ] Archive the reviewed configuration, firmware identification, dependency versions, wiring revision, calibration, tool data, fault tests and known limitations. Separate private machine backups from public documentation.
- [ ] Demonstrate recovery on a spare or isolated installation. Record startup, shutdown, emergency response, inspection intervals and when recalibration is required.
- [ ] **Accept** when the owner signs off the evidence, a clean restore passes regression checks and the released revision is identifiable. Reopen affected phases after hardware, firmware or control changes.

## Decisions still needed

| Due | Question | Evidence or decision owner |
| --- | --- | --- |
| P0 | What parts, tolerances and working envelope define success? Record the legacy profile units separately. | Owner supplies a representative job and acceptance limits. |
| P1 | Which drives and switches are installed per axis? Is there a probe, brake or real feedback? | Machine inspection, datasheets and continuity records. |
| P2 | Does the target host meet deadlines and does 7i95t_1pwmd match the board readback and routed outputs? | Integrator records stress results and actual pin report. |
| P3 | Which stop behavior, cooling supervision and restart conditions are required? | Owner and electrical reviewer sign the fault matrix. |
| P4 | Can the GUI modules be redistributed, and which Python/Qt versions work on the target? | Maintainer records provenance and an offline compatibility test. |
| P4 | Which existing CAM workflow meets the [programming and editor requirements](#programming-and-g-code-editing)? | Owner reviews the comparison before adoption. |
| P8 | Which knob detents, tool-change workflow and display resolution pass the panel mockup? | Operator approves a mock workflow before live commands. |

**Expansion after release.** Track remaining step generators, encoder channels, field I/O, connector conflicts, supply headroom and enclosure space. Consider rotary and spindle feedback separately from the early probe upgrades. Each addition needs a resource review, defined fault behavior and regression tests before activation.
