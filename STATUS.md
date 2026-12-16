# Engineering status

**MVP motion** - [XYZ linear scales](docs/hardware/linear-scales.md) now own actual feedback. E04B shows the scale connections. HAL templates remain inhibited pending F09 and fault integration.

**GUI review** - [Claude adopted the full queue through review 96](docs/gui-integration.md#adopted-baseline-253c56d). The application and controller sources match the reviewed build. Claude reports 773 offline GUI and backend tests passed plus the logic suite. [Windows preview 94](docs/release-inventory.md#portable-windows-preview-94) predates the checked machine bounds tooltip. Use the [offline setup card](docs/offline-setup.md).

**Pending native checks** - [Trial 105](docs/gui-integration.md#paired-sim-trial) checks terminal arcs and pairs the retained CAM files and Run bounds display with status loss, log export and window restart checks. Windows staging and mock tests are complete. Native trial results are outstanding.

**Simulation gate** - [F06](docs/hardware/io-register.md#axis-switch-evidence) confirms one positive-end home and limit per axis. No negative switches. Proposal 75 aligns offline operator home with the SIM endpoints. Review J aligns E06A with the survey. Physical commissioning and native scale monitor integration remain open.

**Earlier investigation** - [Claude's Linux report](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/d69de5b/agent-sync/claude-gui.md) links the acknowledgment hang to a shared tool mapping truncated by the standalone interpreter. Claude isolated the interpreter's HOME and reports 60 SIM passes after also correcting a probe test setup. Require this isolation for future interpreter checks. Exclude earlier builds from controller sessions.

**QElectroTech review J** - [16 sheets](docs/hardware/schematics/qet/3040-Review-J.pdf), including E04B, and [96 proposed conductors](docs/hardware/schematics/conductors.csv).

No physical commissioning credited.

| Area | Current evidence | Next gate |
| --- | --- | --- |
| P0–P1 | [Recovery manifest and owner survey](docs/hardware/survey.md) ready | Private backups, F01–F09 observations and recovery check |
| P2 | [Register](docs/hardware/io-register.md) has 36 functions and three spares | [Candidate routing checked](docs/hardware/firmware.md). Confirm installed image and live panel discovery |
| P3 | [Concept](docs/hardware/cabinet-architecture.md), [native sheets](docs/hardware/schematics/qet/3040.qet) and [load schedule](docs/hardware/bom-loads.md) | Check [bus capacity](docs/hardware/schematics/power.md) and [paths](docs/hardware/schematics/connections.md) against as-found endpoints. Check the [native project and legend](docs/hardware/schematics/qet/README.md) and [E04B routes](docs/hardware/firmware.md). |
| P4 | [Software evidence below](#software-evidence) | Acceptance and integration pending |
| P5–P10 | [Manual state proposal](docs/manual-states.md) and [offline revision rehearsal](docs/cam/README.md#p94-offline-revision-rehearsal) and [inventory and change control](docs/release-inventory.md) | No physical work released |

**Runtime gate** · [Mill constraints](runtime/README.md) match the recorded lathe baseline. Target checks are pending. [Mesa reference archive](reference/README.md) is available offline.

## Software evidence

See the [P4 review and profile map](docs/p4-review.md) against 6cf42d6. GUI results refer to that development branch or the named review commits. Main carries the review evidence. No live profile is released.

| Plan | Evidence | Remaining review |
| --- | --- | --- |
| P4.1 | [Reuse audit](docs/reuse-review.md) and launcher tests | Launcher patch adopted in 1506561. Verify target environment |
| P4.2–3 | [Interface decisions](docs/software-interface.md) and separate mock and LinuxCNC SIM runs | Reconcile installed bindings after hardware survey |
| P4.4 | Claude confirmed the display matrix in 6efacc0 and window unit checks in c9ba977. [Four full-window mock cases](docs/software-interface.md#p84-running-and-paused-display-units) passed on 3bc1e62 and 356d90f | Repeat in SIM |
| P4.5 | Unavailable command checks in cc2b37d. [Unexpected poll exception](docs/gui-integration.md#unexpected-poll-failure) reproduced offline. Poll exception fix adopted as a0c83da. Static audit on 6cf42d6 covered 20 modules, 228 net pins and all 25 GUI declarations | Verify runtime linkage on the integrated candidate |
| P4.6 | [Three CAM trials](docs/cam/README.md), [28 verified interpreter report rows](docs/cam/README.md#independent-interpreter-review) and 12 mock editor round trips | Review [standalone FreeCAD proposal](docs/cam/decision.md) and confirm [retained revisions](docs/cam/freecad/reconciled/README.md) in SIM |
| P4.7 | [Program handoff](docs/program-handoff.md), guided resume through tool change in SIM test 19 and setup invalidation in test 35 | Review actual setup and clearance assumptions separately |
| P4.8 | Panel patch e8340b7 adopted. [Diagnostics matrix](docs/software-interface.md#p48-commissioning-display-acceptance) and offline reconnect checks | Stale reading fix adopted as 367a24d. Verify remaining display changes in SIM. R7 needs owner review |

The [Windows restore rehearsal](docs/offline-recovery.md#windows-rehearsal-evidence) passed 751 tests on the adopted GUI with all 896 restored files unchanged. The [GUI integration queue](docs/gui-integration.md) lists proposals and targeted regression tests. The [manual setup rehearsal](docs/manual-states.md#manual-setup-without-measuring-devices) covers cancellation and retry. The [paired feature comparison](docs/measurement-record.md#paired-feature-comparison) has synthetic coverage only. Owner limits and physical measurements remain open.

## Decision log

| ID | Decision | Reason and reopening condition |
| --- | --- | --- |
| D01 | 7I95T, SPINX1A and allocated 7I73 | Owner selection supersedes older 7I96S design. Revisit only for documented incompatibility. |
| D02 | Custom GUI from commissioning, explicit mock mode | Preserve shop workflow. Independent HAL diagnostics remain available. |
| D03 | Inch-native, display-only unit switch | Preserve wheel feel and program semantics. Changes require owner review. |
| D04 | Retain three enable reservations | Zero spare outputs in the full case. Reopen after drive inspection and stop review. |
| D05 | Manual first cuts supported | Probe and setter optional. Require qualified XYZ feedback before cutting. |
| D06 | Reuse existing CAM | Review [standalone FreeCAD proposal](docs/cam/decision.md) before selecting. Retain G-code editing in both workflows if separate. |
