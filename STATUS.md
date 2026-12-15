# Engineering status

**GUI review** — [23 proposals on 3bc1e62](docs/gui-integration.md) passed 715 combined offline tests. The 24th proposal fixes mock Start recovery and passed 494 targeted tests in combination. The earlier [19-proposal source restore](docs/release-inventory.md#nineteen-proposal-source-restore) matched 867 files before and after the suite. Claude review, clean-start SIM and machine acceptance remain open.

**QElectroTech review G** — [E00–E07](docs/hardware/schematics/README.md) covers survey boundaries, DC, status, motion, spindle and panel. Field verification and safety release remain open. Claude R10 test pin adopted. R7 persistent invalid rapid behavior remains simulation-only.

Electrical review G · 15 December 2026 · No physical commissioning credited.

| Area | Current evidence | Next gate |
| --- | --- | --- |
| P0–P1 | [Recovery manifest and owner survey](docs/hardware/survey.md) ready | Private backups, F01–F08 observations and recovery check |
| P2 | [Register](docs/hardware/io-register.md) has 36 functions and three spares | [Candidate routing checked](docs/hardware/firmware.md). Confirm installed image and live panel discovery |
| P3 | [Concept](docs/hardware/cabinet-architecture.md), [native sheets](docs/hardware/schematics/qet/3040.qet) and [load schedule](docs/hardware/bom-loads.md) | Check [bus capacity](docs/hardware/schematics/power.md) and [paths](docs/hardware/schematics/connections.md) against as-found endpoints. Run `python tools/check_issue_a.py` for document consistency. |
| P4 | [Software evidence below](#software-evidence) | Acceptance and integration pending |
| P5–P10 | [Manual state proposal](docs/manual-states.md) and [offline revision rehearsal](docs/cam/README.md#p94-offline-revision-rehearsal) and [inventory and change control](docs/release-inventory.md) | No physical work released |

**Runtime gate** · [Mill constraints](runtime/README.md) match the recorded lathe baseline. Target checks are pending. [Mesa reference archive](reference/README.md) is available offline.

## Software evidence

Checked against [Claude's GUI handoff at 3bc1e62](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/3bc1e62/agent-sync/claude-gui.md). GUI results refer to that development branch or the named review commits. Main carries the review evidence. No live profile is released.

| Plan | Evidence | Remaining review |
| --- | --- | --- |
| P4.1 | [Reuse audit](docs/reuse-review.md) and launcher tests | Launcher patch adopted in 1506561. Verify target environment |
| P4.2–3 | [Interface decisions](docs/software-interface.md) and separate mock and LinuxCNC SIM runs | Reconcile installed bindings after hardware survey |
| P4.4 | Claude confirmed the display matrix in 6efacc0 and window unit checks in c9ba977. [Four full-window mock cases](docs/software-interface.md#p84-running-and-paused-display-units) passed on 3bc1e62 and 356d90f | Repeat in SIM |
| P4.5 | Unavailable command checks in cc2b37d. [Unexpected poll exception](docs/gui-integration.md#unexpected-poll-failure) reproduced offline. Static SIM audit covered 19 modules, 191 net pins and all 25 GUI declarations and endpoint sets on 356d90f | Review 06c2ea4 and repeat checks on the integrated profile |
| P4.6 | [Three CAM trials](docs/cam/README.md), 12 standalone interpreter passes and 12 mock editor round trips | Review [standalone FreeCAD proposal](docs/cam/decision.md) and confirm [retained revisions](docs/cam/freecad/reconciled/README.md) in SIM |
| P4.7 | [Program handoff](docs/program-handoff.md), guided resume through tool change in SIM test 19 and setup invalidation in test 35 | Review actual setup and clearance assumptions separately |
| P4.8 | Panel patch e8340b7 adopted. [Diagnostics matrix](docs/software-interface.md#p48-commissioning-display-acceptance) and offline reconnect checks | Review 5b00278 for stale commands and HAL readings. Verify failure feedback in SIM. R7 needs owner review |

The [GUI integration queue](docs/gui-integration.md) lists proposals and targeted regression tests. The [manual setup rehearsal](docs/manual-states.md#manual-setup-without-measuring-devices) covers cancellation and retry.

## Decision log

| ID | Decision | Reason and reopening condition |
| --- | --- | --- |
| D01 | 7I95T, SPINX1A and allocated 7I73 | Owner selection supersedes older 7I96S design. Revisit only for documented incompatibility. |
| D02 | Custom GUI from commissioning, explicit mock mode | Preserve shop workflow. Independent HAL diagnostics remain available. |
| D03 | Inch-native, display-only unit switch | Preserve wheel feel and program semantics. Changes require owner review. |
| D04 | Retain three enable reservations | Zero spare outputs in the full case. Reopen after drive inspection and stop review. |
| D05 | Manual first cuts supported | Probe and setter optional. Evaluate feedback after baseline measurements. |
| D06 | Reuse existing CAM | Review [standalone FreeCAD proposal](docs/cam/decision.md) before selecting. Retain G-code editing in both workflows if separate. |
