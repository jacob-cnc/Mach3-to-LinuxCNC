# Commissioning checklist

- [ ] Back up the actual Mach3 profile and VFD settings.
- [ ] Record motor, drive, VFD, supply and controller model numbers.
- [ ] Trace physical wiring with power isolated; document voltage and polarity.
- [ ] Verify independent E-stop and safe spindle/drive inhibit.
- [x] Select and purchase the Mesa 7I95T and SPINX1A.
- [ ] Record the 7I95T firmware and map axis outputs, machine I/O and SPINX1A signals.
- [ ] Verify PWM operation, analog speed scaling and VFD run/stop behavior.
- [ ] Verify axis scale, direction, travel and switch behavior at reduced speed.
- [ ] Verify homing, soft limits, spindle speed and cooling through the custom GUI.
- [ ] Verify wired 7I73 panel operation, Start/Pause behavior, overrides and loss of communications.
- [ ] Check X/Y/Z handwheels in Incremental and Velocity modes. Verify that IN/MM changes only the display at every knob setting.
- [ ] Test fault response and loss of communications.
- [ ] Measure backlash, repeatability and accuracy; record results.

See the [intended architecture](../README.md#intended-architecture) and [hardware photos](../docs/hardware/photos/README.md).


## Optional measurement upgrades

These checks apply only when each device is installed. See the [qualification plan](../PROJECT_PLAN.md#probing-and-tool-height).

- [ ] Qualify the workpiece probe against a known reference and verify failed cycles preserve work offsets.
- [ ] Qualify the tool height setter independently and verify tool changes preserve the work datum.
