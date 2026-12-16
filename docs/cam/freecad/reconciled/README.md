# P9.4 editor revisions for SIM review only

For each plate source (inch or mm) and post unit (G20 or G21), compare the same basename in the following locations.

| Stage | Location | Meaning |
| --- | --- | --- |
| Original | ../generic/*-v1-*.txt | Export before operator review |
| Edited | *-v1-*.txt | Original with the offline review comment |
| Regenerated | ../generic/*-v2-*.txt | Changed depth, comment lost |
| Reconciled | *-v2-*.txt | New depth with the review comment restored |

The current Windows editor saves CRLF. Its exact saved and mock-loaded copies are under windows/. The parent LF set is derived for Linux replay and awaits a native editor run. Each directory has its own SHA256SUMS. Two revisions can look identical on screen and have different hashes. Keep the byte format throughout a trial.

1. Run python tools/check_cam_editor.py /path/to/trusted/gui from main with the GUI test dependencies. This checks Save As against the platform fixtures and compares the reconciled digest to the mock load.
2. In the chosen fixture directory on Linux run sha256sum -c SHA256SUMS. Select one v2 case. Record its source, post units, line ending, digest, GUI commit and SIM profile. Use a byte-preserving copy if the loader requires a different extension.
3. In an isolated LinuxCNC simulation compare the staged file hash and controller-selected path with the reviewed copy. Record the tool prompts, setup, interpreter result and final state. Verify opening v1 separately cannot replace the active job. Record any digest mismatch as an unresolved revision change.

No SIM result or physical release is implied. The edit here is a comment only. A changed machining command needs its own review.

## Active revision rehearsal

The Windows mock editor check passed on adopted GUI f40797b and combined review tree 6b4dbc15. For each of eight retained v2 files the fixture injects running, paused and single-block wait into both editor and mock backend. Each of these 24 cases opens the corresponding v1 and rebuilds its preview. The test checks that Save As cannot overwrite the selected v2 snapshot, the editor sends no load, the backend independently refuses a direct load and the selected v2 path and SHA-256 survive. After returning to idle, only explicit loading selects the v1 digest. The original v2 bytes must still match. These tests do not run the program or observe a native controller.

The cross-platform editor test opens each LF v1 and v2 job followed by its CRLF counterpart. It requires the original staged bytes to survive both opening and explicitly loading the second revision. Use [30a5271 after 111f233](../../../gui-integration.md#p86-source-revisions-after-the-six-patch-trial) for this check. The earlier combined snapshot 356d90f predates the source identity fix and failed the original four v2 pairs.

## Standalone replay

Use an isolated Linux interpreter host with no running controller. Require [d69de5b](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/d69de5b) or a reviewed successor with the private HOME fix. Earlier standalone interpreter checks can truncate the controller's shared tool mapping. The two setup and travel patches 352c93b and 154350e alone are insufficient.

From the trusted GUI checkout, set `main` to the absolute main checkout path. Record both revisions and the interpreter version. The first test substitutes a fake launch and checks the private HOME. Stop if the test is absent or fails. The batch also gets its own empty HOME as a second precaution. Keep the temporary folder private for inspection.

~~~sh
set -eu
python -B -m pytest -q tests/logic/test_program_check.py::test_interpreter_runs_with_a_private_home
python -B -m unittest discover -s "$main/tools" -p 'test_cam*.py'
cam="$main/docs/cam"
report=$(mktemp)
echo "Standalone CAM report saved at $report"
batch_home=$(mktemp -d)
echo "Private batch directory $batch_home"
HOME="$batch_home" python -B tools/check_cam_outputs.py "$cam"/freecad/generic/*.txt \
  "$cam"/purecut/controlled/*.txt "$cam"/freecad/reconciled/*.txt \
  "$cam"/freecad/reconciled/windows/*.txt > "$report"
python -B "$main/tools/check_cam_report.py" "$report" \
  --baseline agent-sync/evidence/cam-report-51a0c08.txt
~~~

Run this in a shell script. Preserve the report even on failure. The final check validates both reports against all 28 basename and SHA-256 pairs. It compares move counts and printed XYZ extents within each FreeCAD group and across runs for both CAM systems. This catches a change common to every copy of a job. Investigate any difference before replacing a baseline. A match cannot establish identical intermediate paths, precision beyond four printed decimals or report provenance. Retain the native command exit status separately.

Require 28 passing rows and exit code 0. Exit 1 reports a blocked batch and 2 indicates missing arguments or interpreter. Compare each printed input digest to the exact fixture, especially for duplicate basenames. The hashes precede CRLF normalization. This trial uses synthetic T1 and T2, G54 at (4, 4, -2) inches, start pose (1, 1, 0) and an empty spindle. The stock SIM tool table has only a placeholder T1. Reconcile the virtual setup before any separate SIM comparison.

On Windows all 28 hashes and subset scans passed. The 16 retained edits matched their corresponding generic files with only the review comment and platform line endings changed. These results cover input identity and syntax. The [earlier 28-file interpreter report](../../README.md#independent-interpreter-review) predates HOME isolation. A fresh native batch on the corrected checker, SIM tool prompts and final state remain open.

## Reposting to the same filename

The Windows offline editor suite passed all seven tests on adopted GUI 1e691aa (20.142 seconds) and combined tree 57d9dcef (20.270 seconds). In the same-path test, each of eight v1 copies was loaded from a temporary plate.ngc. A replacement file containing the corresponding v2 bytes took its place. Loading from the stale editor was refused. Reopening and previewing the replacement kept the v1 path and digest selected until an explicit second load selected the v2 digest. The original staged v1 bytes survived. These trials cover both LF and CRLF fixture sets on Windows. Controller selection in LinuxCNC SIM remains open.

## Guided resume after arcs

Run `python -B tools/check_cam_resume.py TRUSTED_GUI_ROOT` from main against the combined review through proposal 44. The fixture uses the four retained LF v2 files and synthetic tool entries. For each file it selects twelve source lines immediately after arcs, checks the generated text against the restart subset and compares every remaining parsed move and source-line number with the original.

Through proposal 43 all 48 plans failed the subset check because a standalone arc had no center. Correcting that alone left 24 path mismatches. Four-decimal formatting shifted some starting coordinates by up to 0.00005 inch. Combined tree a8794e2c passed all 48 comparisons. This is an offline comparison using the same reader for both paths. It does not check native interpretation, clearance, physical motion or operator approval.

### Independent decimal comparison

The same command checks every explicit motion line in eight LF FreeCAD revisions and four controlled PureCutCNC exports. It verifies file hashes against SHA256SUMS and the [PureCutCNC report](../../purecut/controlled.json). For these specific absolute-coordinate posts, the test derives the preceding XYZ and feed values from the literal source words using decimal arithmetic independently of the GUI reader. It checks tool and length register, units, spindle command, approach order and height, exact return coordinates and feed, unchanged remaining source lines and restart subset acceptance.

| Retained exports | Matched plans | Expected refusals |
| --- | ---: | ---: |
| FreeCAD v1 and v2 | 804 | 48 |
| PureCutCNC v1 and v2 | 594 | 20 |
| Total | 1,398 | 68 |

All 1,466 motion lines on a8794e2c produced the expected result. Refusals required missing absolute coordinates or an unset feed. The earlier four-decimal formatter failed the independent comparison on all twelve files, including a feed of 3.93701 rounded to 3.937. The approach comparison checks the programmed arithmetic only. These results do not establish clearance, controller behavior or suitability for a real restart.
