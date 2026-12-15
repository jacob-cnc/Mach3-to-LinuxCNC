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
