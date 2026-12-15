# Engineering status

**QElectroTech review D** — [E01–E07](docs/hardware/schematics/README.md) covers survey boundaries, DC, status, motion, spindle and panel. Field verification and safety release remain open. Claude R10 test pin adopted. R7 persistent invalid rapid behavior remains simulation-only.

Electrical review D · 14 December 2026 · No physical commissioning credited.

| Area | Current evidence | Next gate |
| --- | --- | --- |
| P0–P1 | [Recovery manifest and owner survey](docs/hardware/survey.md) ready | Private backups, F01–F08 observations and recovery check |
| P2 | [Register](docs/hardware/io-register.md) has 36 functions and three spares | [Candidate routing checked](docs/hardware/firmware.md). Confirm installed image and live panel discovery |
| P3 | [Concept](docs/hardware/cabinet-architecture.md), [native sheets](docs/hardware/schematics/qet/3040.qet) and [load schedule](docs/hardware/bom-loads.md) | Review [Review D paths](docs/hardware/schematics/connections.md) against as-found endpoints. Run `python tools/check_issue_a.py` for document consistency. |
| P4 offline | [Software interface](docs/software-interface.md) ready for review | Claude reports a mock Run tab at [2e151b9](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/2e151b9c853c810b07d46d6bebaa3a79c7674c1a). Guided resume appeared in bee0bae and awaits review. Check [panel transfer functions](docs/hardware/panel-bom.md#decode-contract) before live work |
| P5–P10 | Pending | No physical work released |

**Runtime gate** · [Mill constraints](runtime/README.md) match the recorded lathe baseline. Target checks are pending. [Mesa reference archive](reference/README.md) is available offline.

## Decision log

| ID | Decision | Reason and reopening condition |
| --- | --- | --- |
| D01 | 7I95T, SPINX1A and allocated 7I73 | Owner selection supersedes older 7I96S design. Revisit only for documented incompatibility. |
| D02 | Custom GUI from commissioning, explicit mock mode | Preserve shop workflow. Independent HAL diagnostics remain available. |
| D03 | Inch-native, display-only unit switch | Preserve wheel feel and program semantics. Changes require owner review. |
| D04 | Retain three enable reservations | Zero spare outputs in the full case. Reopen after drive inspection and stop review. |
| D05 | Manual first cuts supported | Probe and setter optional. Evaluate feedback after baseline measurements. |
| D06 | Reuse existing CAM | Compare candidates before selecting. Retain G-code editing in both workflows if separate. |
