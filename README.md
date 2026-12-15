# ChinaCNCzone 3040 mill conversion to LinuxCNC

[Wiring legend by device, pin and bus](docs/hardware/schematics/legend.md)

[Power distribution and terminal counts](docs/hardware/schematics/power.md) · [Open 3040.qet · QElectroTech review G](docs/hardware/schematics/qet/3040.qet) covers the operator panel and cabinet. [Project notes](docs/hardware/schematics/qet/README.md). Issue A PDF and Draw.io are historical.

[Electrical drawing set A](docs/hardware/schematics/README.md) · [Review PDF](docs/hardware/schematics/mill.pdf) · [Connection schedule](docs/hardware/schematics/connections.md). Proposed circuits only.

This project replaces the Mach3 USB controller on a three-axis 3040 mill with a **Mesa 7I95T** Ethernet motion controller and a **Mesa SPINX1A** spindle interface. The plan retains the existing stepper drives, motors, VFD and 2.2 kW spindle.

**Status** — Both Mesa boards have been purchased. Wiring, firmware and the LinuxCNC configuration still need verification before commissioning.

## Intended architecture

| Function | Signal path |
| --- | --- |
| Motion control | LinuxCNC PC → Ethernet → Mesa 7I95T |
| X, Y and Z | 7I95T step/direction outputs → existing stepper drives → axis motors |
| Spindle speed | 7I95T hardware PWM → SPINX1A → isolated analog speed command → VFD → spindle |
| Spindle run and direction | 7I95T control signals → SPINX1A switching outputs → VFD control inputs, subject to the VFD settings |
| Machine inputs | Home and limit switches → 7I95T field inputs → LinuxCNC |

## Conversion plan

Start with the [project plan](PROJECT_PLAN.md). It covers recovery, hardware qualification, electrical review, simulation, commissioning, GUI migration and acceptance testing. **P0 is open** — preserve the working Mach3 setup and agree on measurement targets before disassembly.

The [integration roadmap](PROJECT_PLAN.md#integration-roadmap) connects the [codebase](PROJECT_PLAN.md#codebase-architecture), [Mesa allocations](PROJECT_PLAN.md#mesa-allocation-worksheet) and [cabinet drawings](PROJECT_PLAN.md#control-cabinet-drawing-set). The [unit policy](PROJECT_PLAN.md#inch-and-metric-behavior) uses inches internally and starts the GUI in inches, with metric display and entry available.

The [Industry CAM reuse contract](PROJECT_PLAN.md#industry-cam-reuse-contract) proposes a familiar PyQt5 interface and file naming scheme. The mill will have its own XYZ motion map. Use the custom GUI for simulation, commissioning and production. The [fixed 7I73 panel](PROJECT_PLAN.md#fixed-operator-panel) has dedicated XYZ handwheels, cycle buttons and override controls. Changing display units preserves physical jog scale. Reserve [workpiece probe and tool setter](PROJECT_PLAN.md#probing-and-tool-height) connections now for optional early installation.

[Programming software selection](PROJECT_PLAN.md#programming-and-g-code-editing) remains open. Evaluate existing open-source CAM tools. Keep G-code editing in the control GUI and require it in any separate programming environment.

## Quick access

[Local Mesa manuals and firmware](reference/README.md) · [LinuxCNC documentation](https://www.linuxcnc.org/docs/html/) · [Lathe-compatible mill runtime](runtime/README.md)

## Current work

Start with the [engineering dashboard](STATUS.md), [owner survey](docs/hardware/survey.md) and [mock software interface](docs/software-interface.md).

## Electrical design in progress

[Panel BOM and pinouts](docs/hardware/panel-bom.md) · [Firmware evidence](docs/hardware/firmware.md) · [Mean Well supply candidates](docs/hardware/bom-loads.md#mean-well-din-rail-candidates)


Start with the [master I/O register](docs/hardware/io-register.md) and [cabinet architecture](docs/hardware/cabinet-architecture.md). Revision A reserves 39 functions. All physical assignments await review. The proposed design uses all six isolated outputs.

## Project references

- [Machine baseline and retrofit plan](docs/machine-baseline.md) and [commissioning checklist](commissioning/README.md)
- [Original Mach3 setup guide](docs/3040-mach3-oem-manual.md) and [OEM source inventory](docs/source-inventory.md)
- Mesa manuals for the [7I95T](https://www.mesanet.com/pdf/parallel/7i95tman.pdf) and [SPINX1A](https://www.mesanet.com/pdf/adapter/spinx1aman.pdf)

## Agent sync and handoff notes

Read the [latest handoff](agent-sync/HANDOFF.md#handoff-notes) before starting work. Use the [handoff template](agent-sync/README.md#handoff-notes) to record changes, verification results and the next step.
