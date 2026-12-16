# P9 / Measurement record and exception log

**Unassessed.** This is a private record template for later qualification. No axis measurements or production tolerances have been established. Keep raw readings, customer jobs, instrument identifiers and setup records in the private evidence folder. Publish only sanitized conclusions.

## P9.1 interrupted SIM shift 187

[Selected transcript](shift-187.txt) from the built-in demo in a fresh headless LinuxCNC SIM profile. GUI aaa1030 with [refresh 178](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/fb3d547) and [walkthrough 187](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/7385a06) produced tree e83c689. In an isolated, network-disabled guest the SIM integration fixture started the controller. The guest used `MILL_SIM_SHIFT=1 QT_QPA_PLATFORM=offscreen python3 -B tools/sim_walkthrough.py /tmp/shots` with no program argument.

The trial reset the simulated controller, selected Machine On, homed, checked the Set Z hint, confirmed T1 and set XYZ work zero. Start was refused before Check. After Check, the staged SHA-256 matched the demo. One new Start dispatched the program. Pause held the reported XYZ unchanged across two samples spanning a screenshot and one second of observation. Offsets, tool and staged bytes matched. A panel Start resumed the paused cycle without another program dispatch. The observed line changed from 9 to 10. End work XYZ was (0.25, 0, 0.25) inches, T1 remained selected, spindle command was stopped and the GUI confirmed Machine Off.

Trial 185 stayed idle. Trial 186 waited for two usable samples before the press and reported no fresh Start request. In 187 the walkthrough kept processing GUI events while the simulated panel command ran and released the button in a finally block. No controller freshness limits changed.

This covers a deliberate SIM pause with an intact setup. It does not establish recovery after a fault, lost position or power interruption. Physical inspection, shutdown and acceptance of the owner reference job remain open.

## Freeze before comparison

| Record | Initial | Restart |
| --- | --- | --- |
| Evidence ID, operator, reviewer, date and environment | | |
| Machine, software, drawing and configuration revisions | | |
| [Reconciled program](cam/README.md) SHA-256 and simulation evidence | | |
| Stock, workholding, fixture and datum revision | | |
| Tool table and offset evidence, instrument calibration and uncertainty | | |
| Cold and warm definitions, elapsed times, duty cycle and duration | | |
| Interruption, recovery decision and shutdown record | | |

Agree on limits and a decision rule for instrument uncertainty before collecting results. Use the same approved limits and reference points for both runs. If a target, setup or limit changes, preserve the original report and identify the comparison as a new series.

| Characteristic | Limit and units | Metric equivalent | Evidence and uncertainty | Owner approval |
| --- | --- | --- | --- | --- |
| Absolute position error and spread by axis | | | | |
| Homing spread and reversal by axis | | | | |
| Warmup and restart drift | | | | |
| XY squareness, tram and runout with reference span | | | | |
| Spindle speed error at each requested point | | | | |
| Pocket, bore, hole spacing, depth and circularity | | | | |
| Test duration and duty cycle | | | | |

## Linear readings

From the repository root, supply new private output filenames. The template is generated once. The second command expects a completed copy. The JSON report goes to standard output. The optional Markdown report uses a new file and includes the source digest.

~~~sh
python -B tools/measurement_review.py --template blank.csv
python -B tools/measurement_review.py readings.csv --markdown review.md
~~~

This proposed layout repeats the plan's minimum sample in each run and thermal condition. Two runs times two conditions times three axes times 35 readings gives 420 rows. Per axis and condition use five home references and five observations for each of two approach directions at each of three ordered stations. This is a data grouping, not a motion sequence. The owner must approve the test scope. Preserve additional trials separately.

Keep the first six columns unchanged. For each row, supply unit (in or mm), target, independent reading, instrument ID and evidence ID. Target and reading share the specified unit and signed reference frame. Use the same external datum for home observations across the series. Controller coordinates alone cannot measure homing repeatability. Record the actual time, temperature, calibration and setup under the evidence ID.

- Error equals reading minus target. Each group reports signed mean, maximum absolute error and spread (maximum minus minimum).
- Reversal compares positive and negative approach means at one station. It does not isolate mechanical backlash from fixture, instrument or control effects.
- Thermal change compares warm minus cold means. Restart change compares restart minus initial means at matched condition, station and approach.
- The JSON uses exact rational strings. Markdown rounds for readability. The script cannot verify provenance, instrument precision or owner approval. Successful calculation leaves acceptance unassessed.

## Compare a frozen linear plan

The optional [linear comparison](../tools/linear_limits.py) supplies no default tolerances. Before collecting observations, complete one row per axis, retain the reviewed CSV and store its SHA-256 in the separate approval record. Use private, unused output paths. The owner must approve the limits, the uncertainty model and the decision rule before relying on the comparison.

~~~sh
python -B tools/linear_limits.py template linear-plan.csv
python -B tools/linear_limits.py compare linear-plan.csv readings.csv linear-review.json --sha256 APPROVED_PLAN_SHA256
~~~

Use decimal values in the axis row's unit (`in` or `mm`). Enter signed targets for home, near, middle and far. For each metric enter a nonnegative upper limit and a nonnegative uncertainty bound for that **derived metric**. The tool does not propagate instrument uncertainties. This plan assumes one bound per metric and axis across both runs and conditions. If the setup requires different bounds or asymmetric limits, keep this comparison unassessed and record a separate reviewed analysis.

| Metric | Compared quantity | Checks |
| --- | --- | ---: |
| position | Largest absolute error among five observations at a travel station | 72 |
| spread | Range of those five readings | 72 |
| home_spread | Range of five home readings | 12 |
| reversal | Magnitude of positive minus negative approach means | 36 |
| thermal | Magnitude of warm minus cold mean error, including home | 42 |
| restart | Magnitude of restart minus initial mean error, including home | 42 |

The proposed rule compares the absolute observed value with its limit. **Within** means the value plus uncertainty is at or below the limit. **Outside** means the value minus uncertainty is above it. **Overlap** covers the remaining cases, including when the lower bound just touches the limit. Retain the signed differences for diagnosis. Investigate outside and overlapping results in the exception record. Successful execution only means the comparison was calculated.

The JSON records both file digests, exact values in both units, 276 individual comparisons and counts by result. A changed plan digest or a mismatch against any frozen station target stops calculation. Keep instrument and evidence IDs with the original readings. The digest checks file identity and cannot establish approval, calibration or physical accuracy.

## Reference job and exceptions

Use [the common plate](cam/README.md) only as a candidate. Confirm the representative production job separately. Link each inspected feature to the reviewed revision and record inspection results independently of the axis worksheet.

| Feature and units | Nominal | Preview | Commanded | Indicated | Part measurement | Limit | Disposition |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Pocket width and depth | | | | | | | |
| Bore diameter and circularity | | | | | | | |
| Hole coordinates and spacing | | | | | | | |
| Profile size and squareness | | | | | | | |

| Exception ID | Run and timestamp | Expected and observed | Evidence | Suspected category | Owner | Action and retest ID | Disposition |
| --- | --- | --- | --- | --- | --- | --- | --- |
| | | | | | | | |

Separate geometry, tooling, workholding, measurement and controls hypotheses. Count unexpected motion, missed deadlines and communication faults separately for the endurance interval. Missing records are unknown. Any nonzero count fails the plan's zero-event criterion. Retain every failed run and link the subsequent investigation and retest. Do not close acceptance with unexplained drift, lost position, incomplete evidence or unsigned limits.

## Endurance interval review

Before the run, record the approved duration, definition of active time, minimum active seconds and how each event is counted. Keep one private CSV per run, including failed attempts. Preserve raw logs separately and give each retest a new run ID linked in the exceptions table. Use this header and replace the synthetic example values.

```csv
run,start_utc,end_utc,active_s,unexpected_motion,missed_deadlines,communication_faults,evidence
demo,2026-12-15T23:59:50Z,2026-12-16T00:00:00Z,8,0,0,0,log-a
demo,2026-12-16T00:00:00Z,2026-12-16T00:00:10Z,7,0,0,0,log-b
```

Each row includes its start and excludes its end. Enter counts for that interval alone. Record explicit zeros only where monitoring was continuous. Leave unknown readings blank. From main, supply the CSV, run ID, planned UTC start, duration in seconds and minimum active seconds. The 20-second example only exercises the parser.

```text
python -B tools/endurance_review.py ../private/demo.csv demo 2026-12-15T23:59:50Z 20 15
```

Save the JSON alongside the raw evidence. Exit 2 indicates malformed or conflicting records. Exit 1 indicates reported events, incomplete records or insufficient active time. Review both failures and gaps even when one dominates the result. Recorded totals are lower bounds when data is missing. Exit 0 means ready for human review. The checker cannot verify source logs, monitoring continuity within a row, representativeness or signoff.

## Paired feature comparison

For the [retained FreeCAD v2 rehearsal](cam/README.md#retained-freecad-mock-jobs), start with a private copy of the [24-feature inspection plan](cam/plate-v2-inspection.csv) instead of the generic template in step 1. The blank limits intentionally block comparison until reviewed. Use separate copies for different program digests. These nominal dimensions describe the synthetic design. They do not authorize a cut.

Use G54 at stock top centre. Depth is positive downward from that face. H1 through H4 follow the four drilling locations in program order, starting at negative X and negative Y. They are inspection IDs, unrelated to tool length registers. Measure each pair's spacing along the named axis. Check each centre against the same independent datum so a common shift cannot disappear in the spacing calculation.

The outside pass is only 0.125 inch deep in 0.5 inch stock. Compare the inner wall of that groove around the retained island, away from rounded corners, with the 3 by 2 inch design. The 3.125 by 2.125 inch cutter-centre spans and 3.5 by 2.5 inch stock are different quantities. For the pocket use the final 0.150 inch depth, not the first 0.125 inch pass. The drill tip endpoint alone does not define full-diameter hole depth. Record unavailable stage values as `?` and retain the measurement method for each radius and diameter.

Use [feature_review.py](../tools/feature_review.py) for linear dimensions on the initial part and the part made after a restart. Run these commands from main with a private folder outside the repository. The tool reads files only. It cannot establish which program actually ran.

1. Create the candidate plan with `python -B tools/feature_review.py PRIVATE/limits.csv --template`. Replace the sample rows with the owner's approved feature IDs, units (`in` or `mm`), nominal and absolute lower and upper values. Each ID must be unique. For a signed hole position include the datum and axis in the ID. For a linear deviation such as squareness record the reference span separately. Never enter angles, spindle speeds or unrelated physical quantities as lengths.
2. Freeze the plan and reviewed program before recording measurements. Run `python -B tools/feature_review.py PRIVATE/limits.csv --sheet PRIVATE/pair.csv PRIVATE/reviewed.ngc`. Retain independent copies of both inputs. The worksheet includes their SHA-256 values on every row. Changing either file, even its line endings, requires a new series. The hashes detect mismatches but cannot authenticate approval.
3. Complete both rows per feature. Use a single unit within each row. Enter preview, commanded, independently indicated and measured part values for the **same dimension and datum**. A tool center path is not a finished diameter. Use `?` for unavailable or incomparable values. Enter a nonnegative absolute part measurement uncertainty or `?` and a private evidence ID linking the raw data, setup, instrument and operator record. Leave the generated IDs and hashes intact.
4. Retain the two selected program snapshots separately with their controller selection evidence. Run `python -B tools/feature_review.py PRIVATE/limits.csv --compare PRIVATE/pair.csv PRIVATE/reviewed.ngc PRIVATE/initial.ngc PRIVATE/restart.ngc`. Keep the JSON in the private record. All three program files must match byte for byte. Missing, duplicate or unexpected feature rows stop the calculation.

Results use exact rational strings in inches and millimeters. Each run's `error` is the reported value minus nominal. Each `step` is the named stage minus the preceding one, in worksheet order. The restart comparison subtracts initial from restart at each stage. Missing values propagate as null. For the part only, the report compares measurement plus and minus the stated uncertainty with the inclusive limits. A contained interval lies wholly inside, an outside interval is disjoint and a crossing interval overlaps a boundary. Missing measurement or uncertainty leaves the interval unknown.

For each feature, `part_change_interval` gives the signed restart difference plus and minus the sum of the two stated uncertainty bounds. For example, a change of +0.001 inch with each reading bounded by ±0.001 inch gives −0.001 through +0.003 inch. With `includes_zero` true, unchanged size is consistent with those bounds. A wholly positive or negative interval indicates a difference under the stated bounds. Missing either measurement or either bound leaves the interval null. This arithmetic assumes no cancellation of common errors and assigns no confidence level.

These comparisons locate differences without assigning cause. Check geometry and post settings for preview-to-command changes, machine and measurement setup for command-to-indicator differences, and tooling and workholding for differences on the part. Record exceptions above. Acceptance remains unassessed pending the owner's decision rule, repeatability review and separate endurance evidence.

## P9.3 edited plate restart rehearsal

Run `python -B tools/check_cam_editor.py TRUSTED_GUI_ROOT --restart -v` in the offline Qt environment. This extends the [P9.4 edit trial](cam/README.md#p94-offline-revision-rehearsal). Each new Python process verifies the five retained inputs, starts a fresh mock without a loaded program, opens the reviewed edit, rebuilds the preview and explicitly loads it. Both passes use the same synthetic setup, check the selected bytes, require one dispatch, confirm T1, T2 and T1 in order, check the programmed feed and depth, and finish with mock power off.

All seven editor tests passed on Windows with tree 7a340715. Each of four initial and restart pairs matched at 6,488 simulated 50 ms samples per run. The hash covers ordered sample number, program state, line, units, work system, tool and change request, length compensation, feed, spindle command, manual pump prompts and machine and work XYZ. The inch and metric CAD sources also matched each other within each output unit.

| Output | Observed trace SHA-256 on this build |
| --- | --- |
| G20 | `ffd840955cb5c784e6fe0c16260b07c66939b86f641f9984a09543f9f2f2f467` |
| G21 | `d6fdbcacdeb2e9f97412889204551ca636abcdb4f81f973c69414a6c0209ea19` |

These hashes describe sampled mock behavior. The unit field differs across posts. The test compares repeat runs directly and does not require these historical hashes on future builds. Separate evidence is needed for native interpreter behavior, an actual controller restart, measured drift and the approved limits.

## Offline interruption rehearsal

For the P8.7 single-block check run `python -B tools/check_mock_shift.py TRUSTED_GUI_ROOT --single-block`. This adds a fresh mock per unit system. Pause partway through X, select single block, inject stale data and begin a Start press 20 ms before recovery. Hold for six simulated seconds. Position must stay fixed. Release and hold Start again for six seconds per block. The first press must finish X without advancing Y, the second must finish Y and a third must finish M2. The idle request count must stay unchanged during both moves.

Both unit cases advanced incorrectly on the [23-proposal trial](gui-integration.md#reproduce-the-combined-changes) fb69f90f. Both passed on b9dfd9bd with fb7b3ee added. This checks the mock only.

For fault recovery run `python -B tools/check_mock_shift.py TRUSTED_GUI_ROOT --fault --single-block --restart`. The offline fixture holds Start through a zero-feed fault after the X leg, loads the corrected job and checks 300 samples per unit system at 20 ms intervals. The mock must stay idle with fixed X and Y, no moving axes, zero commanded spindle speed, cleared manual prompts and no new Start request. Replaying the consumed request must fail. A release and fresh press must allow Y to finish at 0.5 inch, followed by mock power off.

Both G20 and G21 failed the initial stopped-state check on published GUI 3d4ec76 with 500 RPM still commanded. Neither baseline case reached the fresh-press check. Combined review tree 57d9dcef through proposal 39 passed both full sequences and the separate single-block and restart trials. Each unit system yielded 228 matching restart samples. This records offline behavior only. Both pumps remain manual.

From main run `python -B tools/check_mock_shift.py TRUSTED_GUI_ROOT` in the mock test environment. It imports only the fake clock, test helpers and mock backend from that tree. Programs are synthetic temporary files. No controller profile is opened.

For the P9.3 offline comparison add `--single-block --restart`. The restart check launches two isolated Python processes per unit system with the same temporary job. Each verifies cold state, homing, selected path, unchanged offsets and tools, idle completion and mock power off. Compare the job digest and the entire sequence of reported states and XYZ positions at 20 ms simulated intervals. Require exact repeatability within each unit system and agreement to eight decimal places in inches across units. Independently check ordered positive X then positive Y motion, interior samples on both legs, constant Z and the endpoint. These are software fixture checks, never machine tolerances.

On the 35-proposal tree df22c0e3, both G20 and G21 produced 228 matching samples per run. Synthetic deviations including a diagonal shortcut and a reversal failed even with the expected endpoint. Sampling cannot establish motion between observations. These runs restart the mock process only. The measured reference job and physical restart remain open.

Four runs passed on [6f14f21](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/6f14f21) and separately on that revision with b9dec4e, fab5753 and 0015b84 applied. For each of G20 and G21, compare an uninterrupted run to a second run on a fresh backend. Both begin without a loaded job or home reference and explicitly enable, home and load. The second run pauses within the first segment, disconnects, injects wheel counts and holds Start through reconnect. No extra command or new Start request appeared. Position and pause persisted. Release and a fresh press resumed the mock.

All runs finished idle at X 0.25, Y 0.5, Z 0 inches with unchanged work offsets and tool table, then powered off in the mock. Each pair used byte-identical input. A fresh backend does not reproduce an OS reboot or prove display recovery, controller state, retained calibration, actual feed hold, part quality or reference-job acceptance. Never infer physical restart permission from the mock sequence.
