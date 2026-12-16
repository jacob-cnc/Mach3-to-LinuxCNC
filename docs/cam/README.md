# P4.6 | Common CAM comparison plate

[Conversational milling options and GUI plan](conversational.md)

## P9.2 preview and interpreter

Review 131 adds the checked approach to Run's bounds tooltip. Compare the recorded machine pose at Check time with the actual start before relying on the endpoints. This does not establish fixture clearance.
[Standalone results](approach-131.txt) use LinuxCNC 2.9.4 rs274 with machine XYZ (1, 2, -0.5), G54 (3, 3, -2) and T1/T2 lengths 1 inch. Results are in inches. Line 18 retains XY, then line 19 reaches (3.5625, 2.6875) for all four posts.

**Verify the approach separately.** Run and Edit assume work X0 Y0 Z0. Line 18 of each retained plate commands only Z. The standalone interpreter fixture starts at work X−3 Y−3 inches, so the plot puts this first vertical move at a different XY location. Line 19 reaches the same XY target from different starting points. Review 130 labels this assumption without changing the program or its approval state.

[Canonical motion records](preview-130.txt) came from standalone LinuxCNC 2.9.4 in isolated Debian 13 using GUI 080f7e7, simulated G54 (3, 3, −2) inches and T1/T2 length 1 inch. These records are independent of live machine position. Run `python -B tools/compare_plate_preview.py TRUSTED_GUI_EXPORT` from main to replay against the plotting reader. The reader was identical in ebfb3b7.

After aligning the initial XY position, all 524 source lines with motion across four v2 files matched in order, type and endpoint within half the last printed decimal. Maximum component differences were 0.000050000 inch for G20 and 0.000001890 inch for G21. All 48 XY arcs passed direction and radial consistency checks. A changed X endpoint and reversed arc were separately rejected. Only lines 18 and 19 changed when aligning the plots. Initial Z, continuous interpolation, cutting clearance, actual travel and part dimensions are outside this comparison.

## LinuxCNC restart and CAM identity

[Trial 129](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/4343af7e91d6e414a330935b6a45213e0b8626a4) on 080f7e7 passed in isolated Debian 13 with LinuxCNC 2.9.4 and offscreen Qt. The [two controller sessions](sim-129.txt) used separate backend processes and one temporary SIM profile. The first stored T1, T2 and G54. The second recovered those values without rewriting them. Both began unhomed with no selected file or pending Start. The tool and parameter files matched byte for byte after the second shutdown.

In each session the [reconciled metric G21 plate](freecad/reconciled/plate-mm-v2-G21.txt) required a fresh Check. The selected controller path contained the exact reviewed bytes before and after Check. Run's Copy SHA-256 returned the same 64 digits as the [retained digest](freecad/reconciled/SHA256SUMS) to a substitute clipboard. Both interpreter checks reported 132 moves within simulated limits. No program Start or physical motion was requested.

The [initial setup failure](sim-129-initial.txt) compared G54 floats exactly. The rerun printed 2.9999999999999996 for 3 inches. Only the G54 comparison allows 1e-9 inch absolute rounding error. This is a numerical comparison, independent of machining tolerances.

## P9.4 selected revision after restart

### Retained SIM selection 181

From main in the offline Qt environment, use a clean GUI export. The four [retained comparison plates](freecad/reconciled/README.md) contain a review comment and the regenerated depth. Open without resaving to preserve the exact bytes.

~~~text
python -B tools/check_cam_editor.py TRUSTED_GUI_ROOT --run-digest --restart EditorReview.test_retained_sim_selection
~~~

On GUI aaa1030 each of the four staged programs and each Run checksum matched its [LinuxCNC SIM cycle record](../program-handoff.md#full-sim-cycles-112) in two independent mock processes. The checker validates the manifest and SIM transcript before comparing all 64 SHA-256 characters. It also rejects the earlier edited version, the unedited regeneration and the Windows line-ending variant for each program. The Run button writes to a substitute clipboard during this test.

This links current offline selection to prior controller runs 112 and 132. It does not exercise a controller restart or establish a production job. Recheck edited files independently, even if only line endings changed.

### Full controller cycles 184

The four edited v2 programs from [FreeCAD-Mock-Review.zip](FreeCAD-Mock-Review.zip) completed in isolated LinuxCNC SIM. Two network-disabled guests each ran G20 then G21 with separate temporary controller profiles. The GUI backend and program gate came from [aaa1030](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/aaa1030). A guest-only pytest fixture used the trial 132 cycle sequence with the four edited hashes and the packet's synthetic tool lengths (T1 1 inch, T2 0.75 inch), diameters (0.125 and 0.25 inch) and G54 (3, 3, −2) inches. Each case started homed with tool zero.

| Model | G20 transcript | G21 transcript |
| --- | --- | --- |
| Inch | [inch-G20](cycle-184-inch-G20.txt) | [inch-G21](cycle-184-inch-G21.txt) |
| Metric | [mm-G20](cycle-184-mm-G20.txt) | [mm-G21](cycle-184-mm-G21.txt) |

Each Check reported 132 moves. A fresh panel Start ran the staged bytes. Each simulated T1, T2, T1 request was acknowledged with spindle direction zero. On return to manual idle the fixture checked the selected path and bytes again and required another Check. Final machine XYZ in inches was (3, 1.9375, −0.8031500) for G20 and (3, 1.9375, −0.8031496) for G21. These are simulated endpoints. Physical spindle standstill, cutting accuracy and the owner's reference job remain unverified.

Run `python -B tools/check_plate_cycles.py --feed-edits` on main to compare archive, mock replay, review hashes, controller transcripts and final coordinates. The default command still checks the separate comment-only programs from 112 and 132. Neither command starts LinuxCNC.

### Native feed edit review 183

[Standalone rs274 output and program hashes](feed-183.txt) cover the four archived edit2.ngc files in [the review packet](FreeCAD-Mock-Review.zip). The [replay command and synthetic setup](#retained-freecad-mock-jobs) used GUI aaa1030 in an isolated guest. All four passed the interpreter, subset and simulated travel checks with 132 moves each. This was an interpreter run only. The full controller cycles for the comment-only revisions remain separate.

The archive's edited and generated v2 files differ on line 20 after normalizing line endings. In a second replay, a temporary wrapper around machine.program_check.parse_canon retained the interpreter's unit changes and SET_FEED_RATE and STRAIGHT_FEED calls at N20, N69 and N129 before forwarding the original output unchanged. The transcript groups these calls with each hash in replay order. Both inch posts report 3.0000 in/min on N20 and 3.9370 on N69 and N129 at four-decimal output precision. Both metric posts report 76.2000 mm/min then 100.0000. These values are synthetic fixture inputs.

### Separate feed edit rehearsal

With proposal 85 present, run this from the repository in the offline Qt environment.

```text
python -B tools/check_cam_editor.py TRUSTED_GUI_ROOT --run-digest --restart EditorReview.test_feed_edit_across_regeneration
```

The trial edits a plunge feed, reconciles the edit with regenerated output, and checks the selected file against the temporary review record for that feed edit. It clicks Run's checksum button with a substitute clipboard and compares all 64 characters with that record. The retained SIM cycle hashes above do not cover this modified plunge feed. A fresh mock process repeats selection and playback. Omit `--run-digest` for older GUIs that lack the button.

On combined GUI tree `ae00318015105865bde697af332a4ea8e5429516`, all eight selections matched across inch and metric sources, G20 and G21 posts, and both process starts. Each case reproduced its own 6,488 samples after restart. These are offline comparison plate results. The owner reference job remains open. The separate native restart check below covers one comparison plate.

See the [workflow recommendation and native editor trial](decision.md).

Use the same synthetic part for FreeCAD CAM, PureCutCNC and PyCAM. The first import trials are recorded below. The drawings contain geometry only, with no machine settings or executable programs.

**Import units explicitly.** These R12 DXFs carry unitless coordinates. Import [plate-inch.dxf](plate-inch.dxf) as inches or [plate-mm.dxf](plate-mm.dxf) as millimeters. Verify the profile width before proceeding. Use the opposite file for the second trial. Never scale twice.

| Feature | Inches | Millimeters |
| --- | --- | --- |
| Virtual stock, centered, top Z0 | 3.5 × 2.5 × 0.5 | 88.9 × 63.5 × 12.7 |
| PROFILE outside boundary | 3 × 2, R0.25 | 76.2 × 50.8, R6.35 |
| POCKET centered | 1.5 × 0.75, R0.125 | 38.1 × 19.05, R3.175 |
| DRILL four centers, all sign combinations | X ±1.125, Y ±0.625 | X ±28.575, Y ±15.875 |
| Hole diameter | 0.25 | 6.35 |

## Offline trial

1. Record application version, license, platform, post revision, installation and offline dependencies. Use a separate CAM environment. Start a timer at import. Set G54 at stock top center. Rebuild from the table if import fails and log that cost separately.
2. Use a virtual 0.125 inch flat end mill T1 for the pocket and outside profile and a virtual 0.25 inch drill T2. Pocket to Z -0.125 inch, four blind drill tip endpoints at Z -0.25 inch, then outside contour to Z -0.125 inch. Metric targets are -3.175 and -6.35 mm. These are benchmark depths only. Keep the stock intact.
3. Post one explicit G20 and one G21 job. Record each path, tool change, bounds, clearance, unsupported words and manual edits. Retain raw posts unchanged. Check against the [SIM subset](../program-handoff.md) separately. Record canned cycles or helices as compatibility gaps. Do not load on hardware.
4. Change pocket depth to 0.150 inch (3.81 mm), regenerate and compare untouched features. Time revision separately. Edit a comment in a copy, undo, save and reopen in the programming environment. Identify native, companion or absent editor. Preserve the independent control GUI editor.
5. Save the versioned project, posts, screenshots and timing record for review. Score each row as pass, fail or untested with evidence. Keep a separate result for independent LinuxCNC simulation. No production approval follows from this exercise.

| Candidate | Import and scale | Features and revision | Editor round trip | Posts and time | SIM gaps |
| --- | --- | --- | --- | --- | --- |
| FreeCAD CAM | Pass with explicit scale | CAD and three operations verified | Native widget and companion mock pass | 8 raw posts reviewed | Stock blocked, generic scanner pass |
| PureCutCNC | Pass with source units | Three operations, depth sensitivity | Companion mock pass | 32 posts reviewed | Stock blocked, expanded scanner pass |
| PyCAM | Stock fail, adapter pass | Scripted revision pass | Native untested | [4 raw posts](pycam-samples/) | Missing G17 and G94 |

Regenerate with python docs/cam/build.py. Run python -B -m unittest discover -s tools from the repository root. The geometry tests check normalized entities, corner endpoints and hole dimensions. Actual imports, toolpaths and editor operation need separate trials.

## Review a regenerated job

From the repository root, supply four separate files in order. Use the versioned CAM project that produced the regenerated output, the previous untouched post, its operator-edited copy and the new untouched post. Replace example metadata with the actual job and postprocessor version.

~~~sh
python tools/cam_review.py plate-v2.FCStd raw.ngc edited.ngc regenerated.ngc --job plate-v2 --units inch --origin "G54 top center" --tools "T1,T2" --post "example v1"
~~~

After reconciliation, repeat with `--reconciled final.ngc` pointing at a fifth, separate file. Compare changes_from_regenerated for retained operator edits and changes_from_edited for the intended CAM revision. Compare files.reconciled.sha256 with the staged bytes before interpreting any SIM evidence. Providing this copy leaves the original review flag and exit semantics intact.

Save the JSON output alongside the revisions. Review operator_edits first, then cam_changes. In replacing_edited, minus lines would be removed and plus lines introduced by taking the new post. Reconcile each change in a separate copy. The report includes SHA-256 digests and operator-supplied metadata. Exit 1 flags any byte difference between edited and regenerated files, including line endings that the text comparison normalizes. Exit 0 means those two files match exactly. Exit 2 indicates invalid input. Posts must be UTF-8. This tool neither verifies metadata nor evaluates motion. A matching result confers no approval.

### Check the selected revision

Save the JSON from the review with `--reconciled` as UTF-8 in a trusted record before selection. Preserve that record separately from the working files. Use the path reported by the backend for the selected program. A path copied from the editor may point to a different revision.

```sh
python -B tools/check_staged_cam.py review.json selected-copy.ngc
```

For a quick check before a fresh cycle, select **Run > Copy SHA-256** and paste the full value in place of DIGEST below. Use the original program selection. Guided resume has its own generated file and checksum.

```sh
python -B tools/check_staged_cam.py review.json --run-sha256 DIGEST
```

This compares only the value you supply. If the selection changes, copy again. A match cannot verify the current file or authorize a cycle. Exit 1 means mismatch and exit 2 means invalid input. Use the file command above to read the bytes independently.

For P9.4, also reproduce the saved review from the five retained files. Supply the paths in the same order as the original review and keep the original basenames. The files can live in separate directories.

```sh
python -B tools/check_staged_cam.py review.json selected-copy.ngc \
  --revisions source.FCStd original.ngc edited.ngc regenerated.ngc final.ngc
```

Require both `revisions_verified` and `matches` to be true. The first checks file identities, the original review flag and all recorded diffs. It reuses the recorded job metadata, which still requires independent confirmation. The second compares the selected bytes with the reconciled digest. Neither result clears an outstanding operator review. Duplicate JSON keys or a failed reconstruction produce exit 2. The shorter command skips reconstruction.

The Windows mock editor on df22c0e3 reproduced the review after loading each of four feed-edit cases across both source and output unit choices. A separate CLI check accepted a copy of the reconciled inch-source G20 v2 job and rejected the unedited regenerated post against the same review. Native SIM selection remains open.

Exit 0 means the supplied file matches the recorded reconciled digest. Exit 1 means different bytes, including line endings. Exit 2 indicates invalid or unreadable input. Investigate any mismatch before relying on simulation evidence. The checker cannot authenticate the report, identify the controller's open file independently, detect subsequent edits or establish approval.

## Windows importer trials, 2026-12-15

These are direct importer calls in separate scratch environments. They establish geometric bounds and closure only. They do not measure desktop usability, machining behavior, installation time or post compatibility.

- [FreeCAD 26.3](https://github.com/FreeCAD/FreeCAD/releases/tag/26.3), Windows x86-64 portable archive, build bdfd04f95. Used FreeCADCmd with private configuration files. In a new document per file, set Draft dxfScaling to 1 for mm or 25.4 for inch, call importDXF.insert, recompute and collect shape edges. Group with Part.sortEdges and check each Part.Wire for closure and BoundBox. Six closed wires in both. The unscaled inch control measured 3 mm wide, so an unverified default import is unacceptable.
- [PureCutCNC source](https://github.com/PureCutCNC/purecutcnc/tree/9e49de1c32d628d4d2c0b6ea105e47df17a2f272), Node 24.24.0. Used lockfile-verified esbuild and three. Bundle src/import/dxf.ts as CommonJS for Node. Call importDxfString with the file text, fileName, explicit sourceUnits (inch or mm) and targetUnits mm. Save each returned object as inch.json or mm.json. Both gave six closed shapes with no warnings, four arcs per rounded rectangle and four circles.
- [PyCAM 0.6.4](https://pypi.org/project/pycam/0.6.4/), stock source distribution, CPython 3.11.9. DXFImporter.import_model with each filename returned None. SECTION was read as bytes. A text stream instead failed on str.decode. In a separate experimental copy, decoding the uppercased record tokens as ASCII recovered four closed holes, but the profile and pocket remained fragmented. No modified importer is counted as a pass. This finding is limited to the tested version and runtime.

### PyCAM recovery experiment

Use a disposable copy of PyCAM 0.6.4 on CPython 3.11.9. In pycam/Importers/DXFImporter.py change only `line2 = line2.upper()` to `line2 = line2.decode("ascii").upper()` for these ASCII fixtures. Point PYTHONPATH at that source root and run `python -B docs/cam/pycam_plate.py` from the repository root.

The [fixture adapter](pycam_plate.py) uses PyCAM's parser and contour assembly. It aligns the straight segments with clockwise arcs and rounds endpoints to ten decimal places in source units. Direction correction alone left open contours. With both changes each drawing returned two closed 36-segment rectangles and four closed 32-segment holes. All six bounds matched within 0.00000001 inch. That tolerance checks extrema only. Curves are faceted and this fixture-specific workaround does not establish toolpath accuracy or stock importer support.

### PyCAM scripted comparison

With the same isolated copy run `python -B docs/cam/pycam_post.py`. The [job](pycam_post.py) uses PyCAM 0.6.4 for contour assembly, cutter offsets and GCodeGenerator export. A second inward offset at the pocket corner radius returned five polygons. The script therefore clears with an 11-row raster, follows one inward finish offset, drills at the four imported centers and follows one outward profile offset. The script supplies sequencing, raster, drill moves and deterministic ring starts. This measures a custom integration. No native GUI editor or desktop timing was tested.

| Raw export | Initial import through write | Revised import through write |
| --- | --- | --- |
| G20 | [46.8 ms](pycam-samples/inch-v1.txt) | [49.6 ms](pycam-samples/inch-v2.txt) |
| G21 | [28.2 ms](pycam-samples/mm-v1.txt) | [25.2 ms](pycam-samples/mm-v2.txt) |

One warm Windows run, excluding startup and preliminary checks. No manual edits. Each file has T1/T2/T1, 116 coordinate blocks, X ±1.5625, Y ±1.0625 inches, clearance +0.25 and four drill endpoints at -0.25. Maximum corresponding coordinate difference after conversion was 0.000045 inch rounded up. Only the pocket plunge changes between revisions. The exporter omits explicit G17 and G94, spindle start and tool length application. These samples fail the project setup contract. Offline comparison only. No interpreter or LinuxCNC SIM result claimed.

### Archived measurements

Run python -B docs/cam/import_bounds.py to verify the [archived measurements](import-bounds.json) against the reference, in millimeters ordered as minimum X, minimum Y, maximum X, maximum Y. This rechecks evidence without executing third-party code. To regenerate, supply a folder containing the two JSON results and scaled-report.txt. Its first line is FreeCAD version, followed by each unit and object count on one line, then one line per wire printed with print(w.isClosed(), w.BoundBox). The report rounds coordinates to eight decimal places. Continue with feature construction and both unit posts before choosing a CAM workflow.

## FreeCAD feature and revision trial

[Four native models](freecad/) contain editable Part cuts built from the two DXFs. In each pair, v1 has a 3.175 mm pocket and v2 changes PocketDepth.LengthFwd to 3.81 mm. Stock top center is the origin. The models use four flat-bottom cylinders ending at the target tip depth as a geometric check. The outside cut is a 3.175 mm wide slot tangent to the outside boundary. Actual drill tip shape, motion and work coordinates still need CAM verification.

[Generator](freecad_plate.py) requires FreeCADCmd 26.3 with private user and system configuration files. It changes the Draft import scale in that profile. Set PLATE_DIR to this directory and PLATE_OUT to a fresh disposable folder. Run FreeCADCmd -u user.cfg -s system.cfg with the script path in that folder. Check build-report.txt for PASS. Existing same-name output files may be replaced.

| Input | Import through first reopen | Depth edit through reopen | v1 volume in mm³ | v2 volume in mm³ |
| --- | ---: | ---: | ---: | ---: |
| mm | 1.427 s | 0.237 s | 66060.918347 | 65605.527007 |
| inch | 0.569 s | 1.329 s | 66060.918347 | 65605.527007 |

These are single scripted runs on Windows, excluding application startup. Each reopened model passed one-solid validity, independent volume calculation, four hole-center checks on both sides of the endpoint, and pocket and slot depth checks. The models contain no controller program or CAM job.

## FreeCAD CAM and LinuxCNC post trial

FreeCAD 26.3 generated four jobs and eight text posts from the native models. [Operation bounds and timings](freecad/job-report.txt) and [raw output hashes and scanner findings](freecad/post-review.json) are archived. The raw posts include local paths and remain in the private trial folder. All values are synthetic. No program was sent to a controller.

Run [freecad_job.py](freecad_job.py) with the same isolated FreeCADCmd setup as above. It uses the bundled linuxcnc post and its three-axis test configuration, with zero stock extensions. Each job is rebuilt from the corresponding saved shape. Times from 0.866 to 2.003 seconds include open, toolpath generation, job save and both exports. They exclude application startup and manual work. These trials use the post factory directly, including its internal machine property.

Run python -B docs/cam/check_freecad_posts.py OUTPUT_FOLDER TRUSTED_GUI_ROOT to repeat the [comparison](check_freecad_posts.py). GUI 0879958 was used for the original run.

- Both G20 and G21 outputs explicitly selected G54 and changed tools T1, T2, T1. All four hole positions posted as G81 cycles. The internal paths reached 5 mm clearance. The deeper pocket increased the internal pocket command count from 54 to 103. For each input and output unit pair, every line from the T2 change onward matched across revisions.
- Input units affected rounding. With equal revisions the two G21 bodies matched numerically. G20 output differed by up to 0.001 in on numeric words, including a J offset printed as 0.312 versus 0.313. This measures text differences, not actual contour error. Do not claim unit parity. Check increased export precision and interpreter arc handling next.
- **All eight failed the GUI subset.** G64, G98, G81, R words, omitted G94 and explicit Z on arcs are incompatible with this gate. A Z word at unchanged height can still trigger the conservative helix check. Preserve the gate and trial alternative post settings separately. These failures describe the stock profile only.

## FreeCAD post settings follow-up

These trials use the same four models and GUI 0879958. Choose PLATE_PROFILE in a fresh output directory for each run. The script uses FreeCAD 26.3 internal configuration APIs, including marking the configuration bundle applied so export does not overwrite the trial settings. The original default trial is preserved.

| PLATE_PROFILE | GUI subset | Maximum numeric difference between equivalent source drawings | Observations |
| --- | --- | --- | --- |
| stock | 0 of 8 | 0.001 inch in G20 | Bundled LinuxCNC defaults |
| [precision](freecad/precision.json) | 0 of 8 | 0 | Six axis decimals, five feed decimals, G94, expanded drilling, repeated axes suppressed. The LinuxCNC post still appends G64. The scanner rejects that whole block and later reports missing setup. |
| [generic](freecad/generic.json) | 8 of 8 | 0 | Same precision and cycle settings, generic post with explicit setup, M5 before each change and M5 then M2 at end |

[Generic review files](freecad/generic/) are synthetic offline test inputs only. The project path comment was replaced for privacy. The report records both raw and review hashes. These files have no controller approval. Names identify source drawing units, pocket revision and output units. The numeric comparison pairs like output units and compares motion words from the pocket onward. It does not prove physical accuracy or identical G20 and G21 interpreter behavior.

Run python -B docs/cam/check_freecad_posts.py docs/cam/freecad/generic TRUSTED_GUI_ROOT generic from main. The replay hashes correspond to review_sha256. For private raw outputs substitute the output directory and profile. Expanded trials check all four drill centers and depths with modal coordinates, return height and unchanged drilling and contour sections after revision. The metric pocket endpoints are 0.000001 mm shallower than nominal in these posts. The check allows less than 0.000002 in the output unit.

See the independent interpreter review below for these examples.

## PureCutCNC feature and post trials

The [Node harness](purecut/plate.mjs) uses [PureCutCNC 9e49de1](https://github.com/PureCutCNC/purecutcnc/tree/9e49de1c32d628d4d2c0b6ea105e47df17a2f272) directly. It calls the DXF importer, maps the four circles to drill targets, uses a subtractive pocket and an additive outside boundary, then serializes the project, reads it with decodeProjectFormat and generates the paths in both project units. Feature construction uses the source tree's fixture helper. No desktop interaction is implied. The saved JSON does not embed the post overrides.

Two source drawings × two pocket depths × two output units × two LinuxCNC post configurations gave 16 outputs per trial. All operations were generated from geometry with no engine warnings. The bundled post failed the unchanged 0879958 scanner on G98, G81 and R. The second configuration disables canned cycles and modal motion suppression and uses six decimal places. All eight of those posts per trial passed the scanner. Their four drilling endpoints and all three final depths matched the fixture within 0.00002 mm. In each trial the drilling and contour sections matched across revisions. Equivalent source drawings yielded identical operation text when posted in the same units.

| Trial | v1 pocket plunges in G21 | v1 pocket plunges in G20 | Scripted times in ms, mm v1/v2 and inch v1/v2 |
| --- | --- | --- | --- |
| [Boundary, 3.175 mm stepdown](purecut/boundary.json) | 1 | 2 at the same depth | 331 / 169 / 116 / 134 |
| [Controlled, 3.2 mm stepdown](purecut/controlled.json) | 1 | 1 | 270 / 173 / 82 / 149 |

The two trials use identical plunge entry settings. At the exact boundary G20 generated 1,373 pocket moves versus 690 in the controlled run. The contour also increased from 155 to 307 moves. The scanner did not flag the extra cutting. The layer generator reproduced the duplicate after unit conversion, as detailed below. Treat this as an open unit conversion issue. The alternate stepdown isolates the behavior in a virtual fixture and is not a production recommendation. Timings include import, model construction, project write and reopen, conversion, path generation and four exports per row entry. Exclude bundling and process startup. Each revision was rebuilt independently.

### Replay

In an isolated checkout of the pinned source, use Node 24.24 and esbuild 0.27.7 with lockfile dependencies. Copy plate.mjs into that checkout's root, bundle with esbuild plate.mjs --bundle --platform=node --format=esm --outfile=runplate.mjs and run node runplate.mjs CAM_FOLDER EMPTY_OUTPUT_FOLDER controlled. CAM_FOLDER contains both DXFs. Repeat with boundary in a different folder. Use python -B docs/cam/purecut/check.py OUTPUT_FOLDER TRUSTED_GUI_ROOT from main for each run. [The checker](purecut/check.py) reads report.json and all 16 posts. The generated date can change hashes on replay.

The [controlled examples](purecut/controlled/) include the metric-source JSON project revisions and four expanded text posts for independent offline review. Compare checksums against controlled.json. Their inch-source twins have identical program bodies. See the standalone interpreter evidence below. No machine use, final CAM decision or editor acceptance follows from this comparison.

### Duplicate layer reproduction

For both DXFs, the saved v1 pocket and contour convert to a top of 0.5 inch and bottom of 0.37499999999999994 inch. Subtracting the 0.125 inch step gives 0.375, slightly above the stored bottom. [generateStepLevels](https://github.com/PureCutCNC/purecutcnc/blob/9e49de1c32d628d4d2c0b6ea105e47df17a2f272/src/engine/toolpaths/pocket.ts#L1425-L1443) emits that intermediate value and appends the bottom separately. Both yield -0.125000 relative to stock top at six decimals. This occurs before the postprocessor formats the coordinates. Increasing printed precision alone does not remove the second pass.

[Direct engine probe](purecut/layers.mjs) and [16 measured results](purecut/layers.json) cover two source drawings, two project units, two operations and two stepdowns. Build layers.mjs by the same method as plate.mjs. Pass the parent of the pc-boundary and pc-controlled output folders to the bundled script. It asserts that only the four boundary cases converted to inches produce duplicate displayed levels. Use these as regression evidence for this pinned release. No upstream code was modified or issue filed.

## Independent interpreter review

Claude supplied a [LinuxCNC 2.9.6 replay on 51a0c08](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/f40797b/agent-sync/evidence/cam-report-51a0c08.txt). The current main report checker independently matched all 28 passing rows and consistent FreeCAD move counts and printed extents. This is interpreter evidence supplied by Claude. This historical report predates the [private HOME fix](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/d69de5b) for the SIM acknowledgment hang. Use the [updated standalone procedure](freecad/reconciled/README.md#standalone-replay) for future comparisons. Physical cutting remains unqualified.

[Claude 2905667](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/2905667/agent-sync/claude-gui.md) reports all eight FreeCAD generic and four PureCutCNC controlled files passed standalone LinuxCNC 2.9.6 rs274, travel including swept arcs and the separate subset scan. [Review script](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/2905667/tools/check_cam_outputs.py) uses synthetic tools, pose and G54. These results apply to main ddc2752 samples. No live hardware, collision test or full cycle dispatch is covered.

| Candidate | v1 moves G20 / G21 | v2 moves G20 / G21 | Interpretation |
| --- | --- | --- | --- |
| FreeCAD generic | 83 / 83 | 132 / 132 | Counts and reported extents matched across output units. |
| PureCutCNC controlled | 117 / 111 | 200 / 190 | Reported extents matched. Different line and arc segmentation needs review. |

**Correction to the move-count interpretation in 2905667.** The controlled examples use 3.2 mm stepdown. They are distinct from the 3.175 mm boundary experiment. Running python -B docs/cam/purecut/compare_units.py on the committed copies shows three more pocket lines and three more outside arcs in v1 G20. In v2 G20 there are eight more pocket lines, one fewer pocket arc and three more outside arcs. Drill counts agree throughout. Both units have one v1 pocket plunge and two distinct v2 plunges. This accounts for the six and ten additional posted blocks without evidence of a repeated pocket layer in the controlled files.

Use move counts as a CAM review cue. Compare plunge depths, contour geometry and sequence before concluding that material is cut twice. Keep this comparison outside the single-program Start gate. Matching extents alone cannot establish identical paths.

## PureCutCNC path comparison

Run `python -B tools/compare_purecut.py` from main. The four retained controlled posts use metric source geometry. The script checks their recorded hashes before reading explicit XY cuts. It compares each plunge separately. Counts exclude positioning, plunges and retracts. All distances below are millimeters.

| Operation | G20 / G21 XY segments | G20 / G21 path length | Largest sampled separation at equal progress | Distance from that G20 point to nearest G21 path |
| --- | ---: | ---: | ---: | ---: |
| v1 pocket and v2 first pocket pass | 79 / 76 | 502.95855 / 502.96129 | 0.06655 | 0.06419 |
| v2 final pocket pass | 80 / 76 | 502.24508 / 502.20292 | 0.05646 | 0.05639 |
| Both revisions, outside profile | 12 / 9 | 253.07289 / 253.07051 | 0.00465 | 0.00011 |

The four drill centers and depths matched in both revisions. The profile entry differed by 0.00439 mm. Pocket depths differed by at most 0.0000064 mm. Planar feed values agreed within 0.0001 mm/min and their changes occurred within 0.00005 mm of the same traveled distance.

The comparison uses start radii and incremental I/J centers for XY arcs. It samples equal fractions of cumulative planar length at intervals no larger than 0.01 mm. For the largest paired difference on each pass, it projects that inch-post point onto every metric line and arc, including endpoints. A second check samples the metric pocket paths every 0.002 mm or less. Both calculations show a path difference beyond segmentation. The last column describes one point per pass, not a global maximum or a prediction of part error. These are offline geometric comparisons. Controller interpolation, cutter engagement and measured results remain separate.

### Isolating the unit difference

Both pocket revisions first diverged at engine move 216, before export. The metric and inch engines returned 693 and 690 moves for v1, then 1377 and 1373 for v2. These counts include positioning. The profile differed from its initial rapid. All 16 drilling moves agreed. [Stage results](purecut/stages.json) compare move kind and XYZ endpoints by index, in mm with a 0.000001 mm threshold. After the first mismatch, indices may represent different points.

For a control, keep the inch project and post settings and replace only the move lists with metric moves converted to inches, including chord errors. The largest sampled equal-progress pocket separation fell to 0.000309 mm on the first pass and 0.0003095 mm on the final pass. The post still produced 78 versus 76 segments. This implicates upstream move generation or its inputs in most of the observed difference. The specific algorithm remains unresolved. This diagnostic substitution is for offline comparison only.

Bundle [stages.mjs](purecut/stages.mjs) like plate.mjs in the same pinned checkout. Run `node runstages.mjs <absolute-controlled-directory> <empty-temporary-directory>`. It checks all four normal exports ignoring generation date and CRLF, prints the stage report and writes two diagnostic text files without overwriting existing files. From this repository run `python -B tools/compare_purecut.py --scaled <same-temporary-directory>`. It checks the diagnostic hashes and compares against the retained metric posts.

### PureCutCNC grid comparison

The first pocket difference occurs **before the linear move merge**. The [24 comparisons](purecut/grid.json) use the metric-source projects and compare move kind and XYZ start and end coordinates in mm at a 0.000001 mm threshold. Each triple gives the metric count, inch count and first differing move (one-based, null for agreement). The raw and merged stages gave the same counts and first differences in these trials. The ordinary engine calls matched the traced results.

| Inch bundle setting | Pocket v1 | Pocket v2 | Outside, both revisions |
| --- | --- | --- | --- |
| Default geometry scale, 10,000 per inch | 693 / 690 / 216 | 1377 / 1373 / 216 | 155 / 155 / 1 |
| Matched physical grid, 254,000 per inch | 693 / 726 / 216 | 1377 / 1442 / 216 | 155 / 155 / agreement |

The default metric scale is 10,000 per mm. Changing the inch scale also changes derived constants. This isolates a scale dependency in the outside profile without identifying a unique rounding operation. Matching the grid did not resolve the pocket. Independently converting the two round-join caps from 0.01 project units to the inch equivalent of 0.01 mm left every recorded kind and endpoint identical to its default-cap counterpart in all 12 paired comparisons. Drilling agreed throughout. These disposable variants produce no posted programs and are unsuitable as production settings.

For replay, copy [grid.mjs](purecut/grid.mjs) to the same pinned checkout used for stages.mjs. Bundle there with `esbuild grid.mjs --bundle --platform=node --format=esm --outfile=rungrid.mjs`. From main, run `python -B docs/cam/purecut/grid_review.py PATH_TO_TRUSTED_RUNGRID_MJS`. The [reader](purecut/grid_review.py) runs the bundle in Node, modifying constants only in private temporary copies. It checks the ordinary results against stages.json and stops if the expected constants change. Compare the parsed JSON with grid.json. Two Windows runs matched all 24 records.

### Pocket arc rounding

The metric run passed 18.000000000000004 to the arc step ceiling, producing 19 segments. The [sensitivity trial](purecut/rounding_review.py) optionally rounds down only quotients within 1e-12 above a positive integer in both engines. The [eight cases](purecut/rounding.json) record affected quotients and call counts across the entire run, including repeated trace and ordinary calls. Counts represent calls and can include the same arc twice.

First differing raw move in both revisions, using the grid comparison threshold

| Pocket links | Normal grid | Matched grid | Normal grid with rounding | Matched grid with rounding |
|---|---:|---:|---:|---:|
| Rounded (original) | 216 | 216 | 605 | 605 |
| Straight | 161 | 161 | 464 | All agree |

With original links and normal grid, rounding equalized move counts at 682 for v1 and 1357 for v2. Coordinates still differed. Only the straight-link trial with both adjustments matched all 541 and 1082 moves respectively, before and after merging. Changing links changes the geometry. This experiment leaves the original pocket discrepancy open.

Rebuild grid.mjs as above, then run `python -B docs/cam/purecut/rounding_review.py PATH_TO_TRUSTED_RUNGRID_MJS`. Compare parsed output with rounding.json. Two Windows runs agreed and the original grid replay reproduced all 24 records. No posts were generated for these variants.

## Companion editor trial

On Windows, all eight FreeCAD and four controlled PureCutCNC samples passed the offscreen GUI trial with [editor patch d9b891b](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/d9b891b). Run `python -B tools/check_cam_editor.py PATH_TO_PATCHED_GUI` from main with PyQt5 installed. Use a separate export of the review branch for the GUI.

Each sample produced preview geometry. Changing display units left text intact. Editing a comment invalidated preview, undo restored the text without reviving approval, and redo survived Save As and reload. The original stayed byte-identical. Only explicit load issued a mock command. An external change to the copy blocked a second load.

This tests the shared control editor offline. Native CAM editing, programming-station deployment, owner acceptance of the companion workflow and controller behavior remain separate checks.

## P9.4 offline revision rehearsal

### Retained FreeCAD mock jobs

From main, use the [combined GUI checkout](../gui-integration.md#one-checkout-for-linux-sim-review) as the second path below. Run on a dedicated offline LinuxCNC interpreter host with no controller session. The script only calls the standalone review helper.

```bash
python3 -B tools/replay_freecad_packet.py ../mill-review-62
```

The stock SIM table at e76b60b lacks T2. All four retained edits fail the subset scan on line 121 with only T1. The generic CAM comparison also used different offsets. This replay checks the archive and program digests, then supplies temporary synthetic tools and parameters matching the editor rehearsal. In inches, T1 length and diameter are 1 and 0.125, T2 values are 0.75 and 0.25, G54 is (3, 3, -2) and machine XYZ starts at (0, 0, 0) with an empty spindle. Keep the controller files unchanged.

Append `--subset-only` for a portable scan. All four passed that scan on aafab5ab. Without the flag, retain the four interpreter rows with their hashes and bounds. Exit 2 means the interpreter was unavailable. Neither mode dispatches a cycle.

[Download the four review cases](FreeCAD-Mock-Review.zip) from GUI tree `aafab5ab`. Archive SHA-256 is `34ddc5fc499c3c55b9de188a6309500ed24eedfa1106fd5fe7ed5bf400fa5060`. **Synthetic setup for offline review only. Never run on hardware.** The archive preserves the exact edited bytes used in Windows playback. The folder prefix identifies the model units. The suffix identifies program units. Each case matched 6,488 samples after a fresh process restart with T1, T2, T1 prompts.

For an independent revision check, extract into an empty directory. From main, set `d` to the extracted inch-G20 folder and `selected` to a separate copy selected for review. Keep the original evidence unchanged. A match establishes file identity only.

```bash
python3 -B tools/check_staged_cam.py "$d/edit2.json" "$selected" --revisions \
  "$d/plate-inch-v2.FCStd" "$d/plate-inch-v1-G20.txt" "$d/edit1.ngc" \
  "$d/plate-inch-v2-G20.txt" "$d/edit2.ngc"
```

For a new packet, use the offline Qt environment and a new destination. The export includes restart playback. Regeneration can change line endings and ZIP timestamps. Keep the new digest with its own results.

```bash
python -B tools/check_cam_editor.py TRUSTED_GUI_ROOT --packet review.zip EditorReview.test_feed_edit_across_regeneration
```

Run `python -B tools/check_cam_editor.py TRUSTED_GUI_ROOT --playback -v` with the offline GUI environment. All seven tests passed on 7a340715. Playback extends the feed edit trial through completion for both FreeCAD source systems crossed with G20 and G21 output. The trial uses retained posts, temporary edited copies and a clock-driven mock. It does not invoke FreeCAD or the native interpreter.

Each selected v2 copy matched its review digest before Start and after completion. A single dispatch produced the T1, T2, T1 confirmation sequence with the simulated spindle stopped at each prompt. The mock reported the edited first plunge at 3 in/min and reached the regenerated second depth of −0.15 inch. Final work XYZ was (0, −1.0625, 5/25.4) inches to six decimal places. The tool table and work offsets were unchanged. The simulated setup, including tool lengths and G54, is synthetic. These values are regression expectations only. Native simulation, clearance, measured geometry and owner acceptance remain open.

On 15 December 2026 all six editor tests passed on f40797b and the proposed 6b4dbc15 tree. The added rehearsal changes only the first pocket plunge feed in disposable v1 and v2 copies for both source units and both output units. It preserves the regenerated depth and checks every other line against v2. Each edit invalidated preview. The reviewed digest rejected the edited v1 and untouched v2, then matched the mock backend selection after explicit loading. The feed values are synthetic test inputs. No native simulation or physical run of these copies is claimed.

On the [24-proposal tree](../gui-integration.md#reproduce-the-combined-changes) b9dfd9bd, `python -B tools/check_cam_editor.py TRUSTED_GUI_ROOT -v` passed four offline tests. The platform comparison checks 16 files against both manifests. For each of eight pairs the mock backend reported the LF snapshot path and digest after loading and again after opening and previewing the CRLF copy. Only explicit loading selected the CRLF bytes. The regeneration check also compares the backend selection to the reconciled digest before and after reopening v1 for all four v2 jobs.

Disposable copies with a missing LF file, an altered CRLF file or a duplicate manifest row each failed the check. This verifies mock file selection. LinuxCNC interpreter and SIM evidence must identify the actual files they used.

On a clean export of d9b891b, the companion trial above also exercised all four FreeCAD v1 to v2 pairs (two source units by two output units). The test checked both posted files against generic.json, saved a comment edit on v1 and reproduced that edit in a separate v2 copy. The review caught removal of the comment on direct replacement. The final text differed from v2 by just that comment and retained the revised pocket depth. The source digest covers the v2 CAD model. The job builder and post configuration are separate inputs.

All four explicitly loaded mock snapshots matched the final SHA-256. Opening v1 again issued no new command and left the staged path and bytes intact. This tests file selection while idle. The final copies are temporary, with platform-dependent line endings. For a SIM run, retain the actual final file and report together and check that exact digest. Active-cycle protection and physical acceptance remain separate.

## P8.6 active program protection

The same companion test on d9b891b injected running, paused and single-block wait snapshots into the editor. In each state the editor opened v2, edited a comment, saved a separate copy and built a preview. Load stayed disabled and a direct editor load attempt sent no command. The v1 staged file remained unchanged. Returning to idle did not load anything until explicit selection.

A separate fake LinuxCNC module test on 2905667 found that a direct LiveBackend load during single-block wait issued mode and program_open calls. [Review patch 05fc771](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/05fc771) refused all three active states with no controller calls and allowed idle loading. All 108 backend tests passed with the patch. These are separate offline tests. Repeat on the integrated branch and verify actual single-block transitions in LinuxCNC SIM.

On 74b8c6b the active snapshot, protected revision and same-path regeneration editor trials passed, along with four direct backend checks. Eight new fake-controller cases still allowed a replacement when the interpreter became busy, pause appeared, motion queued or in-position dropped after the displayed idle snapshot or during AUTO acknowledgment.

[Proposal 71](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/bfc8eda8d129c98b0b274dfadbc53339695f7202) samples status before requesting AUTO and again after acknowledgment. It refuses a stale snapshot, failed connection or unconfirmed mode. The 53 focused offline backend tests passed. Separate status reads and program open are not atomic. Native SIM timing and controller-side handling of concurrent requests remain open.
