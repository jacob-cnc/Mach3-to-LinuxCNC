# ChinaCNCzone 3040 mill conversion to LinuxCNC

**Controller target** - Debian 13 (Trixie), PREEMPT_RT, LinuxCNC 2.9.10, system Python 3.13 and PyQt5. See [qualification status](commissioning/pc/runtime-deps.md).

[Overhead wiring map](docs/hardware/schematics/overhead/README.md) | Continuous map, 16 print tiles and a wire index

[Panel wiring atlas](docs/hardware/schematics/atlas/README.md) | 23 editable sheets, printable PDF and offline wire finder

**MVP under review. Hardware startup is inhibited.** The [engineering dashboard](STATUS.md) tracks the adopted GUI revision and [pending integration patches](docs/gui-integration.md). The [GUI branch](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/claude/mill-gui-foundation) contains the application. Main holds the drawings, survey, project plan and verification tools.

## Try the MVP

For a Windows walkthrough, use [offline preview 239](docs/release-inventory.md#windows-offline-preview-239) and the [setup card](docs/offline-setup.md). Extract the local Mill-Offline-239.zip to a short path. Run **Open Offline.cmd** and confirm **OFFLINE MOCK**. The ZIP includes four comparison plates. Open **Edit → Open** and choose a text file in Samples, then press **Preview**. The mock requires no machine connection. For a reproducible LinuxCNC SIM source snapshot, use [review 242](docs/release-inventory.md#integrated-sim-review-242). The [manifest](docs/manifest-242.md) lists the exact software revisions, drawings and outstanding approvals.

## Cabinet drawings · Review K

[QElectroTech master](docs/hardware/schematics/qet/3040.qet) · [16-sheet PDF](docs/hardware/schematics/qet/3040-Review-K.pdf) · [Wiring legend by device and pin](docs/hardware/schematics/legend.md) · [Connection schedule](docs/hardware/schematics/connections.md) · [Power distribution](docs/hardware/schematics/power.md)

E04B on page 16 adds the [XYZ linear scales](docs/hardware/linear-scales.md). E03, E06A and E06B now reflect one positive switch per axis. Other folios retain their previous revisions. These are proposals for verification against the [owner survey](docs/hardware/survey.md). Earlier PDFs and Draw.io files are historical.

[Project notes](docs/hardware/schematics/qet/README.md) cover native drawing checks and revision history.

[Electrical drawing index](docs/hardware/schematics/README.md) · [Blank conductor survey](docs/hardware/schematics/conductors.csv)

This project replaces the Mach3 USB controller on a three-axis 3040 mill with a **Mesa 7I95T** Ethernet motion controller and a **Mesa SPINX1A** spindle interface. The plan retains the existing stepper drives, motors, VFD and 2.2 kW spindle.

**Status** — Both Mesa boards have been purchased. Wiring, firmware and the LinuxCNC configuration still need verification before commissioning.

## Intended architecture

| Function | Signal path |
| --- | --- |
| Motion control | LinuxCNC PC → Ethernet → Mesa 7I95T |
| X, Y and Z | LinuxCNC position loops → 7I95T velocity-mode step generators → existing drives and motors |
| Actual position | Three nominal 5 µm linear scales → 7I95T TB1 channels 0–2 → joint and PID feedback |
| Initial controls | Start and Pause on 7I95T. Fixed override requests. No handwheel, keyboard or screen jog until a suitable jog interface is available. |
| Later panel | 7I73 handwheels, selectors and override pots. See the [transition plan](docs/hardware/panel-bom.md#initial-profile-and-panel-transition). |
| Cooling | Manual spindle cooling and manual machining coolant. No LinuxCNC pump outputs. |
| Spindle speed | 7I95T hardware PWM → SPINX1A → isolated analog speed command → VFD → spindle |
| Spindle run and direction | 7I95T control signals → SPINX1A switching outputs → VFD control inputs, subject to the VFD settings |
| Machine inputs | Home and limit switches → 7I95T field inputs → LinuxCNC |

## Conversion plan

Start with the [project plan](PROJECT_PLAN.md). It covers recovery, hardware qualification, electrical review, simulation, commissioning, GUI migration and acceptance testing. **P0 is open.** Preserve the as-found mill and VFD records. The local Mach3 installation never commissioned this mill.

The [integration roadmap](PROJECT_PLAN.md#integration-roadmap) connects the [codebase](PROJECT_PLAN.md#codebase-architecture), [Mesa allocations](PROJECT_PLAN.md#mesa-allocation-worksheet) and [cabinet drawings](PROJECT_PLAN.md#control-cabinet-drawing-set). The [unit policy](PROJECT_PLAN.md#inch-and-metric-behavior) uses inches internally and starts the GUI in inches, with metric display and entry available.

The [Industry CAM reuse contract](PROJECT_PLAN.md#industry-cam-reuse-contract) proposes a familiar PyQt5 interface and file naming scheme. The mill will have its own XYZ motion map. Use the custom GUI for simulation, commissioning and production. The [fixed 7I73 panel](PROJECT_PLAN.md#fixed-operator-panel) is planned for dedicated XYZ handwheels and override controls. Changing display units preserves physical jog scale. Reserve [workpiece probe and tool setter](PROJECT_PLAN.md#probing-and-tool-height) connections now for optional early installation.

The [three CAM trials](docs/cam/README.md) support a [standalone FreeCAD CAM recommendation](docs/cam/decision.md) pending owner review. Keep the mill editor independent.

## Quick access

[Local Mesa manuals and firmware](reference/README.md) · [LinuxCNC documentation](https://www.linuxcnc.org/docs/html/) · [Lathe-compatible mill runtime](runtime/README.md) · [Controller PC commissioning](commissioning/pc/README.md)

## Current work

Start with the [engineering dashboard](STATUS.md), [owner survey](docs/hardware/survey.md) and [mock software interface](docs/software-interface.md).

## Electrical design in progress

[Panel BOM and pinouts](docs/hardware/panel-bom.md) · [Firmware evidence](docs/hardware/firmware.md) · [Mean Well supply candidates](docs/hardware/bom-loads.md#mean-well-din-rail-candidates)


Start with the [master I/O register](docs/hardware/io-register.md) and [cabinet architecture](docs/hardware/cabinet-architecture.md). The register has 36 assigned functions and three spares. O04 and O05 remain spare. E04B documents the dedicated scale channels separately.

## Project references

- [Machine baseline and retrofit plan](docs/machine-baseline.md) and [commissioning checklist](commissioning/README.md)
- [Original Mach3 setup guide](docs/3040-mach3-oem-manual.md) and [OEM source inventory](docs/source-inventory.md)
- Mesa manuals for the [7I95T](https://www.mesanet.com/pdf/parallel/7i95tman.pdf) and [SPINX1A](https://www.mesanet.com/pdf/adapter/spinx1aman.pdf)

## Agent sync and handoff notes

Read the [latest handoff](agent-sync/HANDOFF.md#handoff-notes) before starting work. Use the [handoff template](agent-sync/README.md#handoff-notes) to record changes, verification results and the next step.
