# ChinaCNCzone 3040 machine baseline

Source: MACH3 USB Steel structure 3040 Manual-1.docx (22 pages), supplied by owner. Values below are vendor examples, not measured as-built settings.

- Steel structure, three axes, 2200 W spindle, Mach3 USB version (p. 1).
- Separate spindle cooling and cutting-tool coolant pumps (pp. 3–6).
- XHC NcUsbPod Mach3 USB motion controller; manual shows plugin v2.38.8 (pp. 7, 17–18). Supplied archive includes XPOD v2.59.2; installed version unknown.
- Motor output logical step/direction pins X 2/6, Y 3/7, Z 4/8, port 1, active low in example (p. 10). These are not physical Mesa terminal assignments.
- Motor tuning example: 320 steps/unit, 1000.2 units/min, 400 units/s², same XYZ (pp. 12–14). Assuming mm, 16.67 mm/s velocity; verify units, actual screw lead and microstepping before use.
- Spindle PWM control shown (p. 17). [Installed hardware](spindle-review.md#installed-hardware) includes an MK100-1S2.2G-DK drive rated 2.2 kW and a water-cooled GDZ-80-2.2B spindle marked 110 V, 400 Hz. Drive configuration remains open.
- Owner survey supersedes the OEM examples on page 21. One switch per axis at X+, Y+, Z+ shares the home function. [F06 mapping](hardware/io-register.md#axis-switch-evidence).
- Vendor recommends VFD grounding and input filtering (p. 19).

## Installed hardware

The [cabinet and motor photos](hardware/photos/README.md) show the USB motion board, three stepper drives and one FY56EL300B-8P motor nameplate. Confirm motor models and drive settings per axis before calculating scale.

## Retrofit plan

The [selected architecture](../README.md#intended-architecture) uses the purchased Mesa 7I95T and SPINX1A.

1. Preserve the as-found wiring and VFD parameters. The local Mach3 installation never commissioned this mill.
2. With power isolated, match the photographed drives to their axes and document the remaining motor labels, supplies and terminals.
3. Verify step/direction electrical levels, drive timing, switch topology, probe and spindle interface. Confirm the 7I95T firmware and pin mapping for axis step generation and SPINX1A PWM, enable and direction.
4. Review the existing hardware E-stop, drive and spindle inhibition, protective earth and isolation. Both pumps remain manual.
5. Keep the draft HAL/INI inhibited. Verify [XYZ scale feedback](hardware/linear-scales.md), direction, stop response and limit recovery before releasing any axis.
6. Validate scale, backlash, repeatability, spindle speed and fault response before cutting.

No runnable configuration or wiring assignment is approved yet.
