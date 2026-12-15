# ChinaCNCzone 3040 mill conversion to LinuxCNC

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

## Before commissioning

1. Back up the working Mach3 profile and VFD parameters. Trace the existing wiring against the [hardware photos](docs/hardware/photos/README.md).
2. Verify that the installed 7I95T firmware exposes a hardware PWM output for the SPINX1A alongside three step generators. Record the firmware name, connector pins and signal levels.
3. Confirm the VFD speed reference, analog input range and run mode. Check the independent emergency stop and spindle inhibit before testing motion.

## Project references

- [Machine baseline and retrofit plan](docs/machine-baseline.md) and [commissioning checklist](commissioning/README.md)
- [Original Mach3 setup guide](docs/3040-mach3-oem-manual.md) and [OEM source inventory](docs/source-inventory.md)
- Mesa manuals for the [7I95T](https://www.mesanet.com/pdf/parallel/7i95tman.pdf) and [SPINX1A](https://www.mesanet.com/pdf/adapter/spinx1aman.pdf)

## Agent sync and handoff notes

Read the [latest handoff](agent-sync/HANDOFF.md#handoff-notes) before starting work. Use the [handoff template](agent-sync/README.md#handoff-notes) to record changes, verification results and the next step.
