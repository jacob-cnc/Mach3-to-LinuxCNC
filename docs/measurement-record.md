# P9 / Measurement record and exception log

**Unassessed.** This is a private record template for later qualification. No axis measurements or production tolerances have been established. Keep raw readings, customer jobs, instrument identifiers and setup records in the private evidence folder. Publish only sanitized conclusions.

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
