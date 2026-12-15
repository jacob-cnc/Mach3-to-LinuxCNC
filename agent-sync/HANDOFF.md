# Handoff notes

### 2026-12-14 - Mesa hardware selected

- **Changes** - The owner purchased the Mesa 7I95T and SPINX1A. The [intended architecture](../README.md#intended-architecture) retains the existing stepper drives, motors, VFD and spindle.
- **Verified** - The [photo index](../docs/hardware/photos/README.md) covers the controller, three drives, one motor nameplate and the VFD. The repository has no validated LinuxCNC configuration or terminal map.
- **Open questions** - Which 7I95T firmware provides hardware PWM alongside three step generators? Which pins will carry PWM, enable and direction? The VFD input mode and driver-to-axis assignments still need confirmation.
- **Next step** - Compare the 7I95T firmware pinout with the [Mesa manuals](../README.md#project-references). Record the firmware filename, PWM channel, connector pins and three available step generators. Label the mapping as proposed until checked against the actual board.

Before changing hardware, preserve the working Mach3 profile and VFD settings. Track physical checks in the [commissioning checklist](../commissioning/README.md).
