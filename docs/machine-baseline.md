# ChinaCNCzone 3040 machine baseline

Source: MACH3 USB Steel structure 3040 Manual-1.docx (22 pages), supplied by owner. Values below are vendor examples, not measured as-built settings.

- Steel structure, three axes, 2200 W spindle, Mach3 USB version (p. 1).
- Separate spindle cooling and cutting-tool coolant pumps (pp. 3–6).
- XHC NcUsbPod Mach3 USB motion controller; manual shows plugin v2.38.8 (pp. 7, 17–18). Supplied archive includes XPOD v2.59.2; installed version unknown.
- Motor output logical step/direction pins X 2/6, Y 3/7, Z 4/8, port 1, active low in example (p. 10). These are not physical Mesa terminal assignments.
- Motor tuning example: 320 steps/unit, 1000.2 units/min, 400 units/s², same XYZ (pp. 12–14). Assuming mm, 16.67 mm/s velocity; verify units, actual screw lead and microstepping before use.
- Spindle PWM control shown (p. 17); the [installed VFD label](hardware/photos/vfd/model-and-power.jpeg) shows an MK100 series drive rated at 2.2 kW. Verify the complete model and configured input mode on the machine.
- Two limit switches per axis according to p. 21. Conflicting home/limit examples on pp. 11, 14–15 and 20; trace wiring rather than copying logical port/pin numbers.
- Vendor recommends VFD grounding and input filtering (p. 19).

## Installed hardware

The [cabinet and motor photos](hardware/photos/README.md) show the USB motion board, three stepper drives and one FY56EL300B-8P motor nameplate. Confirm motor models and drive settings per axis before calculating scale.

## Retrofit plan

The [selected architecture](../README.md#intended-architecture) uses the purchased Mesa 7I95T and SPINX1A.

1. Back up actual working Mach3 profile and VFD parameters.
2. With power isolated, match the photographed drives to their axes and document the remaining motor labels, supplies and terminals.
3. Verify step/direction electrical levels, drive timing, switch topology, probe and spindle interface. Confirm the 7I95T firmware and pin mapping for axis step generation and SPINX1A PWM, enable and direction.
4. Design independent emergency-stop and drive/spindle inhibit circuit; verify protective earth, isolation and coolant interlocks.
5. Create HAL/INI only after pin mapping and measured travel/scale are confirmed. Commission one axis at a time at reduced speed, then home/limits, spindle and probe.
6. Validate scale, backlash, repeatability, spindle speed and fault response before cutting.

No runnable configuration or wiring assignment is approved yet.
