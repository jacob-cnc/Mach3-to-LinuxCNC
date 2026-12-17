# Commissioning checklist

The controller PC is commissioned separately. [PC commissioning](pc/README.md)
covers the operating system, the pinned LinuxCNC version, real-time tuning,
peripherals and the runtime dependencies, and finishes before any item below.

- [ ] Reconcile [Review J fault records J01–J14](../docs/hardware/fault-review.md) with the independently approved test plan and numbered drawing release.

- [ ] Preserve the [as-found recovery record](../docs/hardware/survey.md) including VFD settings and original wiring. Exclude the unrelated local Mach3 installation.
- [ ] Record motor, drive, VFD, supply and controller model numbers.
- [ ] Trace physical wiring with power isolated; document voltage and polarity.
- [ ] Verify independent E-stop and safe spindle/drive inhibit.
- [x] Select and purchase the Mesa 7I95T and SPINX1A.
- [ ] Record the 7I95T firmware and map axis outputs, machine I/O and SPINX1A signals.
- [ ] Verify PWM operation, analog speed scaling and VFD run/stop behavior.
- [ ] Reconcile the [E04B scale connections](../docs/hardware/linear-scales.md) and [F09 observations](../docs/hardware/scale-survey.csv). Confirm encoder direction and decoded pitch independently of drive pulse scale.
- [ ] Review feedback loss, Z retention and the independent stop circuit. Resolve limit recovery before releasing motion in a profile without handwheels.
- [ ] After separate motion approval, verify axis travel, switch behavior and tracking one axis at a time.
- [ ] Verify homing, soft limits and spindle speed. Check spindle cooling and machining coolant independently with their manual controls.
- [ ] Verify wired 7I73 panel operation, Start/Pause behavior, overrides and loss of communications.
- [ ] Check X/Y/Z handwheels in Incremental and Velocity modes. Verify that IN/MM changes only the display at every knob setting.
- [ ] Test fault response and loss of communications.
- [ ] Measure backlash, repeatability and accuracy; record results.

See the [intended architecture](../README.md#intended-architecture) and [hardware photos](../docs/hardware/photos/README.md).


## Optional measurement upgrades

These checks apply only when each device is installed. See the [qualification plan](../PROJECT_PLAN.md#probing-and-tool-height).

- [ ] Qualify the workpiece probe against a known reference and verify failed cycles preserve work offsets.
- [ ] Qualify the tool height setter independently and verify tool changes preserve the work datum.
