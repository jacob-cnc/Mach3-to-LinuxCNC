# P4 and P6.1 / Axis evidence sheet

[axes.csv](axes.csv) reserves X/0, Y/1 and Z/2 from the [SIM XYZ kinematics](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/a536b67/config/sim/industry-mill-sim.ini). Physical assignments, signs and usable travel remain unverified. Work on a private copy until observations are reviewed. Use one row per joint in the supplied order. Leave unknown values empty. Do not import SIM speeds, OEM defaults or settings from the development PC.

| Columns | Record |
| --- | --- |
| positive_direction, usable_stroke_in | Describe positive tool motion relative to the work. Enter measured usable stroke in inches separately from nominal travel. |
| full_steps_rev, microsteps | Full steps per motor revolution and drive multiplier. A drive's pulses per revolution already include the multiplier. Do not multiply them twice. |
| motor_rev_per_screw_rev | Motor turns for one screw turn. Enter 1 only for verified unity transmission. Exact fractions such as 3/2 are accepted. |
| lead, lead_unit | Linear travel per screw revolution in mm or in. Use lead rather than thread pitch for a multi-start screw. |
| max_feed, feed_unit | Highest proposed axis speed including rapid motion, in mm/min or in/min. Convert any per-second source explicitly. |
| driver_hz, board_hz | Independently supported pulse input and generation limits for the actual drive, interface and loaded firmware. Do not use clock frequency as a pulse rating. |
| steplen_ns, stepspace_ns | Effective pulse duration and minimum inactive time in nanoseconds for ordinary single-edge step/direction operation. Check controller quantization and drive requirements separately. |
| evidence_id | Reference a dated source record for the measurements, ratio, settings, rates, timing and reviewer. Keep private identifiers out of Git. |

Run `python -B tools/axis_review.py docs/hardware/axes.csv` from the repository root. Output uses exact integers or rational strings. Exit 1 indicates missing data or exhausted headroom. Exit 2 indicates invalid input. Exit 0 only means all fields were supplied and calculated demand was below the three supplied ceilings for each axis. The tool cannot validate the evidence, direction, installed firmware or suitability of a configuration.

## Independent arithmetic

Convert each metric length to inches once by dividing by 25.4. Pulses per inch equal full steps times microsteps times motor turns per screw turn divided by lead in inches. Demand in Hz equals pulses per inch times inches per minute divided by 60. Subtract demand from each ceiling. The ideal pulse timing ceiling is one billion divided by the sum of pulse and space times in nanoseconds. See LinuxCNC's [scale definition](https://linuxcnc.org/docs/stable/html/config/ini-config.html) and [HostMot2 timing parameters](https://linuxcnc.org/docs/stable/html/man/man9/hostmot2.9.html).

The project plan's synthetic example uses 200 full steps, multiplier 16, unity ratio, 4 mm lead and 3000 mm/min. It gives 3200 pulses per revolution, 800 pulses per mm, 20320 pulses per inch and 40000 Hz. These values appear only in the regression fixture. The sheet carries no assumed operating values.

A positive margin alone says nothing about acceleration, torque, load, drive voltage, backlash, direction setup and hold, controller correction allowance, lost steps or end clearances. Keep homing, limits, sign verification, calibration and motion acceptance open for P6.
