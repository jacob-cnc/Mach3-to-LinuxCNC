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

The [352c93b proposal](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/352c93b) isolates the synthetic setup from persistent SIM parameters. The earlier checker could inherit other offsets, describe incomplete analysis as inside travel and return success with blocked rows. Retain the prior interpreter results as historical evidence. Repeat with the revised checker and the travel analysis patch 154350e on a Linux interpreter host.

From the trusted GUI checkout with both patches applied, set `main` to the absolute main checkout path. Record both revisions and the interpreter version. Run the independent fixture tests before the interpreter batch.

~~~sh
set -e
python -B -m unittest discover -s "$main/tools" -p 'test_cam*.py'
cam="$main/docs/cam"
report=$(mktemp)
echo "Standalone CAM report saved at $report"
python -B tools/check_cam_outputs.py "$cam"/freecad/generic/*.txt \
  "$cam"/purecut/controlled/*.txt "$cam"/freecad/reconciled/*.txt \
  "$cam"/freecad/reconciled/windows/*.txt > "$report"
python -B "$main/tools/check_cam_report.py" "$report"
~~~

Run this in a shell script. Preserve the report even on failure. The final check matches every basename and SHA-256 exactly once against this checkout. It compares move counts and printed XYZ extents for each FreeCAD original and its two comment edits. A match cannot establish identical intermediate paths, precision beyond four printed decimals or report provenance. Retain the native command exit status separately.

Require 28 passing rows and exit code 0. Exit 1 reports a blocked batch and 2 indicates missing arguments or interpreter. Compare each printed input digest to the exact fixture, especially for duplicate basenames. The hashes precede CRLF normalization. This trial uses synthetic T1 and T2, G54 at (4, 4, -2) inches, start pose (1, 1, 0) and an empty spindle. The stock SIM tool table has only a placeholder T1. Reconcile the virtual setup before any separate SIM comparison.

On Windows all 28 hashes and subset scans passed. The 16 retained edits matched their corresponding generic files with only the review comment and platform line endings changed. These results cover input identity and syntax. Native interpreter results on the revised checker, SIM tool prompts and final state remain open.
