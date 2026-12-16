# D06 / Programming workflow recommendation

**Proposed for owner review.** Trial standalone FreeCAD CAM 26.3 on the programming station. Exchange versioned files with the mill. Keep the independent control editor. Do not add a CAM engine to the controller runtime.

The [plate trials](README.md) favor FreeCAD because it retained closed geometry with explicit scaling, preserved the drill and contour sections during the pocket revision, and produced matching inch and metric move counts and bounds in the standalone interpreter. The default LinuxCNC post failed our subset. Pin the tested [generic configuration](freecad/generic.json) for further simulation only. Preserve the T1/T2/T1 order and verify the selected source scale and G54 on every regenerated trial.

An embedded CAM component could share tool selection and eliminate a file transfer. It would also couple release testing to geometry libraries or a browser runtime. Neither approach removes the need to inspect regeneration differences, confirm the loaded file or check tool data. Revisit integration if a timed operator trial shows transfer errors or unacceptable editing overhead.

[Conversational milling proposal](conversational.md) adds a narrow shop-floor workflow for owner review. The standalone CAD recommendation remains in effect.

## Deployment evidence

| Candidate | Maintenance and license evidence | Local prerequisites and tradeoffs |
| --- | --- | --- |
| [FreeCAD 26.3](https://github.com/FreeCAD/FreeCAD/releases/tag/26.3) | Portable build bdfd04f95, [LGPL 2.1](https://github.com/FreeCAD/FreeCAD/blob/main/LICENSE), bundled Editor.py marked LGPL-2.1-or-later | Local binary includes Python, Qt and CAM. The automated job took 0.866 to 2.003 s per rebuild including two exports. Native widget trial below. |
| [PureCutCNC](https://github.com/PureCutCNC/purecutcnc/blob/9e49de1c32d628d4d2c0b6ea105e47df17a2f272/LICENSE) | Apache 2.0, tested source commit dated 2026-12-13 | Local Node bundle required dependencies and build tooling. Keep as fallback pending the exact-boundary repeated layer fix. Controlled examples still differ in segment count. Native posted-file editing unverified. |
| [PyCAM 0.6.4](https://pypi.org/project/pycam/0.6.4/) | GPL v3 in source metadata, PyPI release dated 2019-07-28 | Stock import failed. [Four scripted posts](README.md#pycam-scripted-comparison) required an importer patch and custom clearing logic. Missing setup words and unverified native editing make it a poor MVP fit. |

These are local execution trials with dependencies already present. A disconnected cold start and full desktop workflow remain untested. The [timing records](README.md) cover different operations and cannot rank operator speed. No third-party runtime is redistributed here.

## Unit consistency

The [controlled PureCutCNC comparison](README.md#purecutcnc-path-comparison) found pocket tool-center points more than 0.05 mm from the corresponding metric paths even with matching travel bounds. Keep the fallback under review until the differences are explained. No dimensional acceptance threshold has been set.

The [grid experiment](README.md#purecutcnc-grid-comparison) resolved the outside-profile endpoint difference in a diagnostic build only. Both pocket revisions diverged before linear move merging even with the matched grid. The [arc rounding trial](README.md#pocket-arc-rounding) found agreement only with altered link geometry plus two engine adjustments. Keep the standalone FreeCAD recommendation pending the operator trial.

## Native editing evidence

FreeCAD's Mod/CAM/Path/Post/Gui/DlgPostProcess.py uses Path.Main.Gui.Editor.CodeEditor and reads edited text back into generated output. On Windows the actual widget accepted a comment, restored the original with undo, and restored the edit with redo on all eight generic posts. A second widget read the edited copy and every original remained byte-identical. The harness supplied disk I/O. The [review 79 replay](../operator-workflow.md#review-79-editor-and-panel-evidence) also compared every temporary file against the retained platform bytes and digest. This does not establish desktop file handling.

Run from the repository root in a disposable PowerShell session. Set FC_ROOT to the extracted portable directory and FREECAD_USER_HOME to a private scratch directory. Use the bundled Python interpreter.

~~~powershell
$fc = $env:FC_ROOT
$env:PLATE_DIR = (Resolve-Path docs/cam/freecad/generic).Path
$env:QT_QPA_PLATFORM = 'offscreen'
$env:QT_PLUGIN_PATH = "$fc/lib/qt6/plugins"
$env:PYTHONPATH = "$fc/bin;$fc/Mod/CAM"
$env:PATH = "$fc/bin;$env:PATH"
& "$fc/bin/python.exe" -B docs/cam/freecad_editor.py
~~~

## P9.4 retained operator revisions

The [editor fixtures](freecad/reconciled/README.md) preserve the comment edit and reconciled depth revision for four FreeCAD cases. The [four complete SIM cycles](../program-handoff.md#full-sim-cycles-112) used these exact reconciled v2 bytes.

## Saved job revision 152

**Check the model depth and the generated pocket path together.** In this FreeCAD 26.3 fixture, changing only TrialPocket.FinalDepth from −3.175 to −3.81 mm left the model floor at −3.175 mm. After Save As, reopen and recompute, all four posts had 114 lines. The second pocket pass was missing. Recomputing the operations alone did not restore it.

The [rehearsal](reopen_job.py) builds each v1 job, changes PocketDepth.LengthFwd to 3.81 mm, recomputes the model, updates TrialPocket.FinalDepth, saves a separate v2 job and reopens it. It forces recalculation of the pocket, drill and contour and checks their path minima. Both post units for both models matched all 163 reference lines after substituting only project path and output timestamp. FreeCAD's editor retained the review comment through a separate file and fresh widget. Keep regenerated files separate and check the new digest before use.

Use the bundled Python setup above with a private FreeCAD home. From the repository root choose a new output directory under that home.

~~~powershell
$env:PLATE_DIR = (Resolve-Path docs/cam).Path
$env:PLATE_PROFILE = "generic"
$env:PLATE_OUT = Join-Path $env:FREECAD_USER_HOME "revision-152"
& "$fc/bin/python.exe" -B docs/cam/reopen_job.py
~~~

The automated revision took 1.110 seconds for the metric model and 1.101 seconds for the inch model, including two posts and two comment round trips per model. Timing excludes startup and v1 construction. The harness handled disk I/O offscreen. Human desktop timing, native file dialogs and SIM execution of these newly timestamped copies remain unverified.

### Compare a regenerated v2 plate

From the repository root, select the retained reference by model and post units. For example, compare the metric model posted in millimeters after the rehearsal above.

~~~powershell
python -B tools/check_plate_cycles.py --compare plate-mm-v2-G21.txt "$env:PLATE_OUT/plate-mm-v2-G21.txt"
~~~

Only exact bytes matching the retained SIM sample return 0. A changed file returns 1 and prints its SHA-256. For a changed command, inspect the first difference at the reported candidate line and expected operation. A value of 2 indicates a usage, file or evidence error. The diagnostic comparison skips blank lines and standalone parenthesized comments. It cannot establish semantic equivalence or approve a program.

All four reopened posts matched command lines but had new file digests. For each reference the comparison detected removal of the second pass both with and without its plunge. The plunge-only case still reaches the expected minimum Z, so depth alone cannot show that the pocket was cleared.

## Before selection

1. Time a desktop revision including explicit units, post setup, comment edit, Save As and reopen. If native reopen is unavailable, demonstrate a standalone companion on the programming station and obtain owner acceptance.
2. Preserve the original, edited and regenerated posts. Use [cam_review.py](../../tools/cam_review.py) and resolve lost edits in a separate revision.
3. Run `python -B tools/check_plate_cycles.py` from the repository root to compare all four v2 posts and their checksum list with the retained LinuxCNC transcripts. Preview packaging requires the same check. Each log records 132 moves accepted, stopped-spindle T1/T2/T1 prompts and a manual idle endpoint. This checks existing records across two GUI revisions. Repeat the cycle for changed files and verify active-job protection during concurrent edits separately.
