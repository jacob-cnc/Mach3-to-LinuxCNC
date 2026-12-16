# D06 / Programming workflow recommendation

**Proposed for owner review.** Trial standalone FreeCAD CAM 26.3 on the programming station. Exchange versioned files with the mill. Keep the independent control editor. Do not add a CAM engine to the controller runtime.

The [plate trials](README.md) favor FreeCAD because it retained closed geometry with explicit scaling, preserved the drill and contour sections during the pocket revision, and produced matching inch and metric move counts and bounds in the standalone interpreter. The default LinuxCNC post failed our subset. Pin the tested [generic configuration](freecad/generic.json) for further simulation only. Preserve the T1/T2/T1 order and verify the selected source scale and G54 on every regenerated trial.

An embedded CAM component could share tool selection and eliminate a file transfer. It would also couple release testing to geometry libraries or a browser runtime. Neither approach removes the need to inspect regeneration differences, confirm the loaded file or check tool data. Revisit integration if a timed operator trial shows transfer errors or unacceptable editing overhead.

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

## Before selection

1. Time a desktop revision including explicit units, post setup, comment edit, Save As and reopen. If native reopen is unavailable, demonstrate a standalone companion on the programming station and obtain owner acceptance.
2. Preserve the original, edited and regenerated posts. Use [cam_review.py](../../tools/cam_review.py) and resolve lost edits in a separate revision.
3. Run `python -B tools/check_plate_cycles.py` from the repository root to compare all four v2 posts and their checksum list with the retained LinuxCNC transcripts. Preview packaging requires the same check. Each log records 132 moves accepted, stopped-spindle T1/T2/T1 prompts and a manual idle endpoint. This checks existing records across two GUI revisions. Repeat the cycle for changed files and verify active-job protection during concurrent edits separately.
