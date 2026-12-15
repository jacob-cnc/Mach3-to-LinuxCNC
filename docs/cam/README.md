# P4.6 | Common CAM comparison plate

Use the same synthetic part for FreeCAD CAM, PureCutCNC and PyCAM. All results are pending. The drawings contain geometry only, with no machine settings or executable programs.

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
| FreeCAD CAM | Untested | Untested | Untested | Untested | Untested |
| PureCutCNC | Untested | Untested | Untested | Untested | Untested |
| PyCAM | Untested | Untested | Untested | Untested | Untested |

Regenerate with python docs/cam/build.py. Run python -B -m unittest discover -s tools from the repository root. The geometry tests check normalized entities, corner endpoints and hole dimensions. Actual imports, toolpaths and editor operation need separate trials.

## Review a regenerated job

From the repository root, supply four separate files in order. Use the versioned CAM project that produced the regenerated output, the previous untouched post, its operator-edited copy and the new untouched post. Replace example metadata with the actual job and postprocessor version.

~~~sh
python tools/cam_review.py plate-v2.FCStd raw.ngc edited.ngc regenerated.ngc --job plate-v2 --units inch --origin "G54 top center" --tools "T1,T2" --post "example v1"
~~~

Save the JSON output alongside the revisions. Review operator_edits first, then cam_changes. In replacing_edited, minus lines would be removed and plus lines introduced by taking the new post. Reconcile each change in a separate copy. The report includes SHA-256 digests and operator-supplied metadata. Exit 1 flags any byte difference between edited and regenerated files, including line endings that the text comparison normalizes. Exit 0 means those two files match exactly. Exit 2 indicates invalid input. Posts must be UTF-8. This tool neither verifies metadata nor evaluates motion. A matching result confers no approval.
