# Engineering status

**Target changed 2026-12-16.** Debian 13 (Trixie), PREEMPT_RT, LinuxCNC 2.9.10, system Python 3.13 and PyQt5. Mill first. Earlier Bookworm results remain historical. [Trixie qualification](commissioning/pc/runtime-deps.md) is pending.

**16 December 2026 · Offline review and simulation available. Physical startup is inhibited.**

### MVP priorities

1. **Offline operator review.** Rehearse the manual setup path in [the setup card](docs/offline-setup.md). Compare the posted plate in both units. [Synthetic recording](docs/hardware/linear-scales.md#xyz-path-168) demonstrates feedback displays only.
2. **Controller simulation.** The [Debian 12 SIM launch](runtime/README.md#bookworm-controller-simulation-210c) passed on 1ac74f0 with LinuxCNC 2.9.6. [Two launches on e10dd62](runtime/README.md#sim-variable-file-on-restart-211) preserved the seeded parameter. Claude owns the [controller walkthrough](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/1ac74f0/tools/sim_walkthrough.py). [Shift 187](docs/measurement-record.md#p91-interrupted-sim-shift-187) covers Start, panel pause, resume and Machine Off on GUI tree e83c689, adopted at 8c4ccf0. Keep live unit parity and physical inspection open.
3. **First manual setup.** D05 allows deferring probe and setter qualification. Keep PR4 open for full clearance and failure evidence. Compound handwheel motion remains optional. Both pumps stay manual.
4. **Physical release remains on hold.** Record the first job and acceptance bounds, hardware survey, independent electrical review, feedback direction and pitch, travel and spindle evidence before their respective commissioning gates. The [project plan](PROJECT_PLAN.md) controls sign-off.

| What to use | What it covers |
| --- | --- |
| [Wheel timing](docs/hardware/axis-review.md#p64-isolated-axes-144) and [Start routing](docs/hardware/fault-review.md#p54-button-routing-145) | Claude adopted 142 and 145. [Start recovery 146](docs/hardware/fault-review.md#p54-cabinet-start-recovery-146) and panel sample recovery 149 were adopted. The live draft shares the panel HAL. Only isolated logic and simulation have been exercised. |
| [Windows preview 239](docs/release-inventory.md#windows-offline-preview-239) and [setup rehearsal](docs/offline-setup.md) | Extract the local ZIP to a short path. Run **Open Offline.cmd**. Choose **Edit → Open** to preview the four Samples. Use **Wiring/3040-Overhead.html** to trace wires and **Wiring/finder.html** for diagnostic IDs. |
| [Integrated SIM 242](docs/manifest-242.md) | Restored on Windows with 970 files, 76 offline Qt checks and the overhead viewer. Controller evidence below belongs to earlier builds. |
| [Integrated SIM 228](docs/manifest-228.md#p101-controlled-files) | 961 files verified. The [LinuxCNC draft recovery check](docs/manifest-228.md#sim-draft-conflicts-232) covered T3 and G54 conflicts. See the [drive enable trace](docs/hardware/schematics/legend.md#drive-enable-trace) for drawing review. |
| [GUI 1ac74f0](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/1ac74f0) | Claude adopted all eight patches including the setup exit fix, probe recovery and plate examples. [Setter](docs/sim-setter-192.txt) and [direction](docs/sim-spindle-194.txt) checks are included. |
| [Adopted GUI](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/0555ac8) | Reviews 125, 130 and 131 added XYZ diagnostic positions, revision J traces, the preview origin note and the checked approach. Preview 133 has the same application code. LinuxCNC Check requires a controller session. |
| [Diagnostics correction](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/2963636) | After preview 133 Claude labeled XYZ command, feedback and pulse estimate values as motor coordinates. Compare these rows with each other. Machine DRO values can differ due to offsets. |
| [Probe reviews 135–139](docs/gui-integration.md) | [Adopted by Claude](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/a09a121). Mock checks cover calibration units, compensation warnings, interrupted clearance entries and changed references. Preview 148 includes these patches. |
| [Full SIM cycles](docs/program-handoff.md#full-sim-cycles-112) | Both inch and metric models completed G20 and G21 cycles. Each cross-post matched the same-unit endpoint. The owner reference job and physical measurements remain open. |
| [Integrated restore 134](docs/offline-recovery.md#integrated-restore-134) | All 888 files matched before and after Windows mock rehearsal and drawing checks. This source archive uses adopted GUI 0555ac8. |
| [Integrated manifest 127](docs/manifest-127.md) | All 878 files restored in isolated Debian. LinuxCNC 2.9.4 launched the eight-tab GUI offscreen in E-stop. This was a startup check only. |

**Axis feedback.** [E04B](docs/hardware/linear-scales.md) assigns XYZ table scales to position feedback. The [synthetic loop](docs/hardware/linear-scales.md#closed-loop-model-in-linuxcnc-294) corrected independent displacements. The [discrete model](docs/hardware/linear-scales.md#discrete-5-µm-scale-model) showed residual error even with stable counts. The fake-board trial verified inhibition. The [F09 worksheet](docs/hardware/scale-readings.csv) records rest and both directions for each axis. The [log importer](tools/import_scale_log.py) flags repeated or missing labels and the [reviewer](tools/scale_review.py) reports excluded intervals. Actual counts, scale directions, gains, qualification and stopping performance remain open.

**Cabinet.** [F06](docs/hardware/io-register.md#axis-switch-evidence) records one positive-end home and limit switch per axis and no negative switches. Both pumps remain manual. Use the [survey](docs/hardware/survey.md) to record observed hardware and keep unresolved paths on hold.

**Earlier investigation** - [Claude's Linux report](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/d69de5b/agent-sync/claude-gui.md) links the acknowledgment hang to a shared tool mapping truncated by the standalone interpreter. Claude isolated the interpreter's HOME and reports 60 SIM passes after also correcting a probe test setup. Require this isolation for future interpreter checks. Exclude earlier builds from controller sessions.

**QElectroTech review K** - [16 sheets](docs/hardware/schematics/qet/3040-Review-K.pdf), including E04B, and [96 proposed conductors](docs/hardware/schematics/conductors.csv).

No physical commissioning credited.

| Area | Current evidence | Next gate |
| --- | --- | --- |
| P0–P1 | [Recovery manifest and owner survey](docs/hardware/survey.md) ready | Private backups, F01–F09 observations and recovery check |
| P2 | [Register](docs/hardware/io-register.md) has 36 functions and three spares | [Candidate routing checked](docs/hardware/firmware.md). Confirm installed image and live panel discovery |
| P3 | [Concept](docs/hardware/cabinet-architecture.md), [native sheets](docs/hardware/schematics/qet/3040.qet) and [load schedule](docs/hardware/bom-loads.md) | Check [bus capacity](docs/hardware/schematics/power.md) and [paths](docs/hardware/schematics/connections.md) against as-found endpoints. Check the [native project and legend](docs/hardware/schematics/qet/README.md) and [E04B routes](docs/hardware/firmware.md). |
| P4 | [Software evidence below](#software-evidence) | P4 software tasks complete on the recorded revisions. Target checks remain open. See the review queue above for subsequent probe work. |
| P5–P10 | [Manual state proposal](docs/manual-states.md) and [offline revision rehearsal](docs/cam/README.md#p94-offline-revision-rehearsal) and [inventory and change control](docs/release-inventory.md) | No physical work released |

**Runtime gate** · [Mill constraints](runtime/README.md) match the recorded lathe baseline. Target checks are pending. [Mesa reference archive](reference/README.md) is available offline.

## Software evidence

Claude adopted probe changes 154–158 in [f597f69](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f597f69). [Interrupted setter return 159](docs/sim-retract-159.txt) remains under review. The adopted version can accept a reading if the controller interrupts the final return. Preview 166 uses the proposed source. Offline mode cannot exercise the return motion.

See the [P4 review and profile map](docs/p4-review.md) against 6cf42d6. GUI results refer to that development branch or the named review commits. Main carries the review evidence. No live profile is released.

| Plan | Evidence | Remaining review |
| --- | --- | --- |
| P4.1 | [Reuse audit](docs/reuse-review.md) and launcher tests | Launcher patch adopted in 1506561. Verify target environment |
| P4.2–3 | [Interface decisions](docs/software-interface.md) and separate mock and LinuxCNC SIM runs | Reconcile installed bindings after hardware survey |
| P4.4 | Claude confirmed the display matrix in 6efacc0 and window unit checks in c9ba977. [Four full-window mock cases](docs/software-interface.md#p84-running-and-paused-display-units) passed on 3bc1e62 and 356d90f | [Run units in SIM](docs/sim-run-116.txt) passed on the reviewed fixture. P8.4 still requires physical comparison. |
| P4.5 | Unavailable command checks in cc2b37d. [Unexpected poll exception](docs/gui-integration.md#unexpected-poll-failure) reproduced offline. Poll exception fix adopted as a0c83da. Static audit on 6cf42d6 covered 20 modules, 228 net pins and all 25 GUI declarations | Verify runtime linkage on the integrated candidate |
| P4.6 | [Three CAM trials](docs/cam/README.md), [28 verified interpreter report rows](docs/cam/README.md#independent-interpreter-review) and 12 mock editor round trips | Review [standalone FreeCAD proposal](docs/cam/decision.md) with the owner. [Trial 111](docs/cam/sim-111.txt) checked all four retained revisions in SIM after failures in [105](docs/cam/sim-105.txt) and [110](docs/cam/sim-110.txt). Matching bounds alone cannot prove path equivalence. |
| P4.7 | [Program handoff](docs/program-handoff.md), guided resume through tool change in SIM test 19 and setup invalidation in test 35 | Review actual setup and clearance assumptions separately |
| P4.8 | Panel patch e8340b7 adopted. [Diagnostics matrix](docs/software-interface.md#p48-commissioning-display-acceptance) and offline reconnect checks | Stale reading fix adopted as 367a24d. [Panel and DRO acceptance](docs/software-interface.md#controller-sim-acceptance-on-16-december-2026) passed in SIM. Physical P5 checks and R7 owner review remain open. |

An earlier [Windows restore rehearsal](docs/offline-recovery.md#windows-rehearsal-evidence) passed 751 tests on the adopted GUI with all 896 restored files unchanged. The [GUI integration queue](docs/gui-integration.md) lists proposals and targeted regression tests. The [manual setup rehearsal](docs/manual-states.md#manual-setup-without-measuring-devices) covers cancellation and retry. The [paired feature comparison](docs/measurement-record.md#paired-feature-comparison) has synthetic coverage only. Owner limits and physical measurements remain open.

## Decision log

| ID | Decision | Reason and reopening condition |
| --- | --- | --- |
| D01 | 7I95T, SPINX1A and allocated 7I73 | Owner selection supersedes older 7I96S design. Revisit only for documented incompatibility. |
| D02 | Custom GUI from commissioning, explicit mock mode | Preserve shop workflow. Independent HAL diagnostics remain available. |
| D03 | Inch-native, display-only unit switch | Preserve wheel feel and program semantics. Changes require owner review. |
| D04 | Retain three enable reservations | Zero spare outputs in the full case. Reopen after drive inspection and stop review. |
| D05 | Manual first cuts supported | Probe and setter optional. Require qualified XYZ feedback before cutting. |
| D06 | Reuse existing CAM | Review [standalone FreeCAD proposal](docs/cam/decision.md) before selecting. Retain G-code editing in both workflows if separate. |
