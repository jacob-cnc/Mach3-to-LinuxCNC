# P4, P6.1 and P6.4 / Axis evidence sheet

## P2.3 closed-loop capacity

Use this offline comparison alongside [axis pulse arithmetic](../../tools/axis_review.py), [F09 observations](linear-scales.md) and the [host stress ledger](host-review.md). Match all four records to the same reviewed candidate and keep the original evidence. No installed values have been established.

Copy [capacity.csv](capacity.csv) privately. Enter X, Y and Z in order. Use the host ledger run ID on all three rows. Record the evidence ID for the configuration, drive and scale limits and simultaneous channel allocation. Supply the positive velocity magnitudes in inches per second for PID MAX_OUTPUT and STEPGEN_MAXVEL in the [velocity-mode design](../../config/review/xyz-scales.hal.in). The checker rejects zero because [PID zero removes the output limit](https://linuxcnc.org/docs/2.9/html/man/man9/pid.9.html) and [HostMot2 zero selects a hardware-dependent maximum](https://linuxcnc.org/docs/2.9/html/man/man9/hostmot2.9.html). Neither represents zero demand.

Use the lowest documented applicable decoded counts per second for the readhead, interface and configured encoder channel. A pulse or A/B cycle frequency is not automatically a decoded count rate. Keep the field blank until the conversion and installed filtering are supported. Do not use panel wheel counts as machine feedback. Record the actual enabled profile, concurrent loads and observed host run separately.

~~~text
python -B tools/capacity_review.py capacity.csv axes.csv scale-readings.csv host-stress.csv --period-ns PERIOD --deadline-ns DEADLINE --expected-cycles CYCLES --count-tolerance TOLERANCE
~~~

Add `--log EXPORT.json` for log-derived F09 observations. Supply the actual servo period, declared response deadline, planned sample count and preselected F09 tolerance. The deadline must fit within the period. Results use exact fractions.

- With `--candidate-ini`, compare each `travel_in` range with measured `usable_stroke_in`. The mill's XYZ mapping uses a common coordinate frame for each axis and its joint. Both ranges must increase, fit the measured stroke and keep the axis inside its joint range. Negative coordinates are valid. The reported unused stroke is a difference of lengths. It cannot establish clearance at either end, origin placement, homing search travel or safe stopping distance. Check those separately against the physical survey.
- Feed demand comes from the axis sheet. The available velocity above programmed feed is the smaller of PID and stepgen ceilings minus feed. A PID request beyond the stepgen ceiling is flagged separately.
- With `--candidate-ini`, the `acceleration_ips2` entry compares axis and joint MAX_ACCELERATION with STEPGEN_MAXACCEL. The review flags axis demand above the joint cap. It also flags a missing finite cap or no positive margin above the larger demand. This is a project review criterion for the velocity loop. [HostMot2](https://linuxcnc.org/docs/stable/html/man/man9/hostmot2.9.html) disables acceleration limiting at zero.

The [03a33cf candidate](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/03a33cf/config/live/industry-mill-live.ini) has the following draft limits in inches per second squared. The margin describes configured limits only. Motor torque, achievable acceleration, feedback polarity and PID tuning remain unverified.

| Axis | Planner | Joint | Step generator | Margin |
| --- | ---: | ---: | ---: | ---: |
| X | 15 | 15 | 20 | 5 |
| Y | 15 | 15 | 20 | 5 |
| Z | 10 | 10 | 20 | 10 |

- The full configured stepgen ceiling is compared against driver, board and step timing limits. Decoded count demand uses the absolute observed pitch candidate at that velocity. Signed pitch remains visible. Counts per period are an average at constant speed, independent of the host response margin.
- Exit 1 means a review hold, including zero margin, host acquisition issues or unresolved feedback. Exit 2 indicates invalid or incomplete input. Exit 0 means only that the supplied numbers cleared these comparisons. The report cannot verify firmware, shared resource limits, evidence provenance, loop stability, overspeed during faults or measured timing on another host.

Run `python -B -m unittest discover -s tools -p test_capacity_review.py` for synthetic examples. One fixture requests 40,000 pulses/s at feed but reaches 101,600 pulses/s at the stepgen ceiling against a fictional 100,000 pulses/s drive. This illustrates why the nominal feed alone is insufficient. None of these numbers is a proposed machine setting.

## P6.3 Coordinated feed hold

[Review 8b18396](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/8b18396b28c9c1e7f60c6ac79133b74637be302d) changes the offline mock only. At 51a0c08 all six XY and XYZ cases drifted away from their commanded lines when each axis braked separately. The first failing XY sample was about 0.000168 in off the line. The proposed mock uses a common path deceleration limited by the axis components. It stops at the segment endpoint if it reaches that point first. That simplification cannot predict physical stopping distance or corner behavior.

Run `python -B -m pytest -q tests/backend/test_coordinated_hold.py` from the reviewed GUI tree. The six cases sample at 5 ms of mock time, check cross-track distance and forward progress through Pause and Start, and compare final coordinates for G20 and G21. Three additional cases check reverse braking and endpoint clipping. The numerical tolerance of 1e-9 in is a software comparison only.

All 230 backend tests passed on the isolated proposal and on the eighteen-patch tree cb70844b. From main, check_run_units.py and check_mock_shift.py with --single-block passed on that combined tree. P6.3 remains open. Preserve synchronized command and feedback traces, identify simulated or inferred feedback, record peak following errors by joint, and compare independent endpoint readings against approved limits after the individual axes qualify.

### Review one synchronized segment

Use [coordination_review.py](../../tools/coordination_review.py) on a private CSV for one straight XY or XYZ segment, including the stationary start and settled endpoint. Preserve the original capture, acquisition settings and mapping alongside the normalized file. Use one Cartesian frame and one unit for all six channels, the planned start and target, and any independent endpoint. Pair simultaneous readings by timestamp. Never substitute a command for a missing feedback channel. This synthetic example deliberately misses the X target by one inch.

```csv
ns,cmd_x,cmd_y,cmd_z,fb_x,fb_y,fb_z
0,0,0,0,0,0,0
10,10,5,-1,10,5,-1
21,25.4,10,-2,25.4,10,-2
```

```text
python -B tools/coordination_review.py ../private/example.csv --unit mm --source synthetic --start 0 0 0 --target 50.8 10 -2 --max-gap-ns 10
```

The example's timestamps and gap limit are parser fixtures. Use a predeclared maximum sampling interval in nanoseconds for actual records. Select synthetic, sim-loopback, step-estimate or encoder according to the capture. The [f40797b SIM HAL](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/f40797b/config/sim/industry-mill-sim.hal) loops each motor command back to its feedback pin. Zero difference on that connection gives no evidence of physical position. For an independently measured endpoint supply both `--measured X Y Z` and `--instrument ID`. Preserve uncertainty and calibration records separately.

The JSON reports observed minus planned endpoints, the largest absolute command minus feedback difference per axis with its sign and first timestamp, and gaps. Lengths are exact fractions in inches and mm. The example produces zero command minus feedback, X endpoint error −1 in and one gap. Exit 1 flags gaps, exit 2 indicates invalid input, and exit 0 indicates processing without detected gaps. Review all deviations against the approved limits independently. Sampled peaks may miss events between readings. This calculation cannot verify timestamp alignment, acquisition completeness, original sensor identity or machine acceptance.

## P6.4 Offline wheel traces

Through proposal 51 (tree b77f97a9), all five offline checks passed. The additional X−, Y− and Z+ cases start inside the mock travel envelope. Together the two directions cover 222 traces and 148 unit comparisons, including the original clipping cases. All 480 source files matched after testing. Native SIM timing and physical wheel direction remain open.

Run `python -B tools/check_wheel_trace.py TRUSTED_GUI_ROOT` from main with the GUI test dependencies. The offscreen Qt window uses a fake clock and the offline mock. On 15 December 2026, both f40797b and the proposed 6b4dbc15 tree passed 76 comparisons each.

Each build produced 114 traces. For X+, Y+ and Z−, both modes and six selector positions, compare steady inches with each direction of unit change using the ribbon 1 ms after the burst. The first four selections must already be moving. The two reserved selections must stay still even after returning to position two. Two additional velocity cases check clipping at the mock Y and Z limits.

All 87 samples per trace matched their baseline for axes, panel and pending Start count. Offsets, tools and command history stayed unchanged. Incremental moves completed the requested travel. Velocity bursts stopped short of the full request and stayed settled through another 200 ms. Native LinuxCNC timing, electrical polarity, physical travel and stopping distance remain unverified.

### Native SIM follow-up

Run `python -B tools/check_sim_contract.py GUI_ROOT --shared-limits --wheels` from main. Both f40797b and 6b4dbc15 match the 21 expected SIM lookup entries and routing to XYZ. Both schedule mux-gen.00 through .02 before jog-select-u in mill-panel-sim.hal. The static audit reports that order separately because stable selections can pass even when transitions lag.

On a disposable LinuxCNC SIM profile, capture the raw selector, converted code, scale, valid flag, enable, wheel count and axis position at servo resolution. Compare a count coincident with a change from throw four to a reserved throw against counts one cycle before and after. Repeat on return to throw two and check for deferred movement. Record evaluation order and sampling phase. Existing native tests 03 and 04 exercise X with stable selections. Keep P6.4 open pending XYZ traces in both modes and unit directions.

### P6.4 X selector transition 142

A count on the same tick as a change from throw 4 to reserved throw 5 commanded 0.100 inch on [2963636](../wheel-142-before.txt). At sample 1220 the raw code was 5 while the converted code was 4 and enable remained true. Conversion already preceded the muxes on this revision, but motion ran first. [SIM proposal 2c56c76](../wheel-142-after.txt) puts the wheel chain between the command handler and motion controller.

| Transition | Count one tick before | Same tick | One tick after |
| --- | --- | --- | --- |
| 4 to 5 before | 0.100 | 0.100 | 0 |
| 4 to 5 proposed | 0.100 | 0 | 0 |
| 5 to 2 before | 0 | 0 | 0.001 |
| 5 to 2 proposed | 0 | 0.001 | 0.001 |

Values are X motor command changes in inches, incremental mode. Endpoints remained unchanged during 300 additional samples at throw 2. Both runs checked consecutive sample numbers across 7,200 servo cycles. The logs retain thread order, transition windows and endpoints. The baseline pass refers to capture integrity. An earlier separate-read trial reported an overrun and was excluded.

The [isolated test](../wheel-142-fixture.txt) was appended to tests/sim/test_sim_integration.py in a disposable LinuxCNC 2.9.4 Debian 13 guest with no hardware or network. Only test_sim_wheel_edge ran. [Streamer](https://linuxcnc.org/docs/html/man/man9/streamer.9.html) ran first. [Sampler](https://linuxcnc.org/docs/html/man/man9/sampler.9.html) ran second in the baseline and twelfth in the proposal, before motion in both. The baseline omitted the final expected-value assertions. Columns are sample, raw selector, converted code, scale, valid, enable, X wheel count and X motor command. The nominal period was 1 ms. The emulator cannot qualify real-time performance.

The live profile still holds jog-select at zero. Verify actual read, decode, enable and motion order separately before any live release. XYZ coverage in both modes and display directions remains open.

### P6.4 XYZ display comparison 143

[Results](../wheel-143.txt) · [SIM fixture](../wheel-143-fixture.txt) · proposal 2c56c76

LinuxCNC 2.9.4 in isolated Debian 13 sampled 39,600 consecutive servo cycles with zero sampler overruns. The three wheel inputs advanced together in X+, Y+ and Z−. Both incremental and velocity modes covered all six selector positions. Each mode used steady inches (attempt 0), IN to MM (1) and MM to IN (2). The two numbers following each position in the log bracket the Qt ribbon click in local sample indices, followed by signed XYZ motor command changes in inches. Baseline markers have no click. The ribbon used an existing SIM snapshot per batch. No physical panel or full-window polling loop was involved.

| Position | Incremental XYZ magnitude in inches | Velocity X and Y magnitude | Velocity Z magnitude |
| --- | --- | --- | --- |
| 1 | 0.002 | 0.010 | 0.010 |
| 2 | 0.020 | 0.040 | 0.040 |
| 3 | 0.200 | 0.181651 to 0.181652 | 0.108595 |
| 4 | 0.200 | 0.109960 to 0.109961 | 0.063341 |
| 5 and 6 | 0 | 0 | 0 |

The table summarizes these input bursts only. Positions 1–3 received 20 counts. Position 4 received two incremental or eight velocity counts. Velocity mode can discard distance when the wheel stops. Both reserved positions held still through return to position 2. All final 200 samples per case were stationary, including 150 after the return. The active cases showed movement around the click window. Every tick checked selector, converted code, scale, validity, enables, mode and raw counts.

Relative to each segment's own starting point, the largest observed component difference across display runs was one printed digit (0.000001 inch). Different absolute starts and six-decimal sampler output limit the comparison. Exact equality, separate axis isolation, live response and stopping distances remain open. Do not use emulator timing for acceptance.

The fixture was appended to tests/sim/test_sim_integration.py on the proposal in a disposable guest. Only test_sim_wheel_edge ran with Qt offscreen. The sampler ran immediately before motion as in 142. An initial five-count incremental burst exceeded the Z observation window. The fixture shortened the burst and retained the stop assertion. Two acquisition attempts timed out using per-batch FIFO reads or the sample-number pin. The retained run read a single continuous FIFO once after all batches. The transcript summarizes the in-memory comparisons.

### P6.4 isolated axes 144

[SIM transcript](../wheel-144.txt) · [Fixture](../wheel-144-fixture.txt) · SIM proposal 2c56c76 on Claude 2963636

All 108 cases passed in isolated LinuxCNC 2.9.4. This repeat of 143 drove one wheel at a time (X+, Y+, Z−). It returned the simulated machine to XYZ (0.75, 0.75, −1) inches before each batch. No other axis changed at the captured precision. Positions 5 and 6 stayed stationary including the return to 2. In every case the final 200 samples were stationary.

| Mode | Display comparison with steady IN | XYZ sample triples compared | Unequal triples |
| --- | --- | ---: | ---: |
| Incremental | IN to MM | 19,800 | 0 |
| Incremental | MM to IN | 19,800 | 0 |
| Velocity | IN to MM | 19,800 | 0 |
| Velocity | MM to IN | 19,800 | 0 |

Six batches of 18 cases produced 118,800 consecutively numbered samples without FIFO overruns. Sampling paused between batches during repositioning. The comparison used absolute motor command values printed to six decimal places in inches. All four maximum differences were zero. The fixture permits a one-digit difference, so inspect the unequal sample counts when repeating. The transcript records the comparisons and endpoints, not every raw sample.

Use the isolated guest procedure in 143 with the 144 fixture substituted. Log columns add the active wheel before selector position. The fixture checks movement around each active display switch and verifies the requested display mode. This resolves the isolated-axis and displayed trace equality questions from 143 at recorded precision. Physical wheel polarity, panel communications, stop response and travel remain unqualified. Live wheels remain inhibited.

## Axis survey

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

## Reading the F09 capture display

In [proposal 86](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/a9657078acc03708910e75f6e675f3a322ce9e34), Diagnostics shows signed X, Y and Z changes from the first accepted sample until capture ends. For example, X −2, Y +3 and Z +0 means two channels changed. Flag unexpected channel movement for review. The signs describe raw counters before calibration. Display units have no effect.

Stale data clears the comparison. A sampled change of at least 2^31 counts from the start discards the interval as a possible wrap or reset. Smaller resets may go undetected. Retain the original endpoint log and independent travel measurements for the worksheet.

## Compare a proposed profile

Append `--candidate-ini path/to/industry-mill-live.ini` to the capacity review command. The report identifies the input by SHA-256. The checker reads a flat inch profile with literal decimal values and rejects includes and continuations. Missing, repeated or unresolved compared assignments hold the review. Repeated unrelated keys such as HALFILE are allowed.

Compare the axis and joint travel ranges, servo period, step scale magnitude, signed F09 scale, separate pulse and space times, PID output and stepgen velocity caps. Both axis and joint maximum speeds must be positive and within the worksheet feed. The calculation leaves motor polarity, HAL routing and physical qualification open.

[Draft 34df011](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/34df011/config/live/industry-mill-live.ini) has matching axis and joint ranges in inches. X runs from 0 to 15.5, Y from 0 to 11.5 and Z from −3 to 0. These draft values are not measurements.

### Minimum scale span including homing

The [LinuxCNC homing reference](https://linuxcnc.org/docs/2.9/html/config/ini-homing.html) distinguishes the coordinate assigned at the latch (HOME_OFFSET) from the final position (HOME). For this switch-based draft, the capacity report's `travel_in.homing` covers both points and both joint limits. It flags a final home outside the joint range or a combined span longer than the measured usable stroke. It accepts a latch outside the soft limits when the reported stroke covers it.

| Axis | Programmed span (mm) | Latch beyond positive limit (mm) | Minimum span (mm) |
|---|---:|---:|---:|
| X | 393.70 | 1.27 | 394.97 |
| Y | 292.10 | 1.27 | 293.37 |
| Z | 76.20 | 1.27 | 77.47 |

If the 400 mm listing represents usable travel and that scale is assigned to X, the difference falls from 6.30 mm to **5.03 mm total**. This is a lower bound on required travel, with no allowance for search overshoot, stopping distance or mounting clearance. Record the actual scale and mechanical endpoints in a common frame. A positive remainder alone cannot establish fit.

GUI 06cd0a2 still has TBD for ENCODER_SCALE and MAX_OUTPUT on joints 0 through 2. A synthetic worksheet exercises the comparison only. Its values must never replace those placeholders.

## Independent arithmetic

Convert each metric length to inches once by dividing by 25.4. Pulses per inch equal full steps times microsteps times motor turns per screw turn divided by lead in inches. Demand in Hz equals pulses per inch times inches per minute divided by 60. Subtract demand from each ceiling. The ideal pulse timing ceiling is one billion divided by the sum of pulse and space times in nanoseconds. See LinuxCNC's [scale definition](https://linuxcnc.org/docs/stable/html/config/ini-config.html) and [HostMot2 timing parameters](https://linuxcnc.org/docs/stable/html/man/man9/hostmot2.9.html).

The project plan's synthetic example uses 200 full steps, multiplier 16, unity ratio, 4 mm lead and 3000 mm/min. It gives 3200 pulses per revolution, 800 pulses per mm, 20320 pulses per inch and 40000 Hz. These values appear only in the regression fixture. The sheet carries no assumed operating values.

A positive margin alone says nothing about acceleration, torque, load, drive voltage, backlash, direction setup and hold, controller correction allowance, lost steps or end clearances. Keep homing, limits, sign verification, calibration and motion acceptance open for P6.
