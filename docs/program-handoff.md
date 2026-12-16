# P4.7 · Program review and handoff

## Full SIM cycles 112

Trial 132 adds the two cross-unit cases to the table below.

The [separate controller session](cam/gates-112.txt) passed tests 30, 42 and 45 on the same revision. A touch-off invalidated a Check pass. The interpreter accepted a G91 example that the supported subset correctly rejected. Switching units preserved the machine and work readings. The log distinguished a rejected MDI from an accepted MDI followed by one interpreter error. Three checks preserved the controller tool mapping's inode and size, and the controller still responded. This last observation does not establish tool persistence after a shutdown.

Two separate Debian 13 guests ran the LinuxCNC 2.9.4 SIM profile from [trial 112](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/83f8077fd24785c434b5fd59703a9e1c4b5e77c3). Both used the same G54 and tool lengths as run 109. Each started with tool zero. The test loaded a hash-pinned snapshot, checked it, simulated a fresh panel Start, confirmed each M6 only with the simulated spindle stopped and verified the unchanged snapshot at idle. Start required another Check after completion.

| Retained source and post | Final machine XYZ in inches | Tool prompts | End state |
|---|---|---|---|
| [Inch model, G20](cam/cycle-112-G20.txt) | 3.000000, 1.937500, -0.8031500000 | T1 → T2 → T1 | Manual, idle, spindle stopped |
| [Metric model, G21](cam/cycle-112-G21.txt) | 3.000000, 1.937500, -0.8031496063 | T1 → T2 → T1 | Manual, idle, spindle stopped |
| [Metric model, G20](cam/cycle-132-G20.txt) | 3.000000, 1.937500, -0.8031500000 | T1 → T2 → T1 | Manual, idle, spindle stopped |
| [Inch model, G21](cam/cycle-132-G21.txt) | 3.000000, 1.937500, -0.8031496063 | T1 → T2 → T1 | Manual, idle, spindle stopped |

The Z difference of 0.00001 mm matches the last clearance commands of 0.196850 inch and 5.000000 mm. This is distinct from the [four-decimal interpreter report](gui-integration.md#review-110-start-pose). Endpoint agreement cannot verify workholding, physical clearance, cut dimensions or scale feedback. [Trial 132](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/5f65a1553c4e0315aada4d9124a3e326f7093e1b) completed the two cross-posts in separate fresh SIM guests. Both matched the corresponding trial 112 endpoint exactly as logged. These trials used different GUI revisions and compare final state only.

To reproduce the cross-posts, follow the trial 112 instructions below using the trial 132 export instead. This evidence branch layers the trial 112 SIM test module with a changed job selection on combined GUI review 131. Use it only for this isolated test.

To repeat on an isolated SIM host, use a fresh trial 112 export for each case. Set MILL_SIM_CAM_DIR to the four LF files staged by [trial 111](gui-integration.md#trial-111-portable-runner). Set MILL_SIM_CYCLE to G20 or G21 and select only tests/sim/test_sim_integration.py::test_47_retained_cam_cycle. The guests used a normal user with Qt offscreen and preloaded gui.run.run_tab. The optional debug file lookups after pytest shutdown are outside the tests. The portable trial 111 runner remains check-only for CAM.

## Standalone LinuxCNC interpreter run 109

On 2026-12-16 an isolated QEMU 11.1 guest with no network or host disk ran Debian 13 LinuxCNC 2.9.4-2+deb13u1 as an unprivileged user. The linuxcnc-uspace package SHA-256 was `b4b8bbefab20e7d3cc797cd3285091eb15a63e0982cca3135d1d4325ce0f8c88`. [Serial transcript](cam/rs274-109.txt) includes the four file digests, extents and test output.

Both FreeCAD source jobs produced the same extents for a given post unit. Each of four retained programs passed the standalone check with 131 moves. In simulated machine inches X spans 1.4375 to 4.5625, Y 1.9375 to 4.0625 and Z starts its range at -1.25. Maximum Z was -0.8032 for G20 and -0.8031496063 for G21, a difference of 0.00128 mm. These bounds use fixture offsets and tool lengths below. They do not establish physical clearance.

All 11 tests passed including eight original/resume pairs spanning both units, both XY arc directions and two program endings. The terminal Y extremes matched within 0.00001 inch and mapped to original line 6. This checks selected extrema, not every interpolated point. Controller loading, GUI Check, window recovery and actual tool prompts remain separate SIM work.

### Reproduction on isolated Linux

Stage trial 105 with `python -B tools/sim_pair.py NEW_FOLDER` from main. This pins GUI f5b1b9f and CAM 679f8fd. With the staged gui folder on PYTHONPATH and as working directory, run the following using a Python with pytest and LinuxCNC rs274 on PATH. Replace /tmp/cam with the absolute staged cam directory. Check the four hashes against inputs.json and require four True results.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from tests.sim.test_program_check_rs274 import sim_copy
from machine.program_check import check_program
from hashlib import sha256
for path in sorted(Path('/tmp/cam').glob('*.txt')):
    with TemporaryDirectory() as folder:
        tmp=Path(folder)
        ini=sim_copy(tmp,(3.,3.,-2.))
        (tmp/'tool.tbl').write_text('T1 P1 Z1 D0.125\nT2 P2 Z1 D0.25\n')
        result=check_program(path.read_text(),ini)
        print(path.name,sha256(path.read_bytes()).hexdigest(),result.passed,result.summary(),result.extents,flush=True)
```

```sh
python3 -B -m pytest -c /dev/null -p no:cacheprovider -s -q --tb=short tests/sim/test_terminal_extreme.py tests/sim/test_program_check_rs274.py
```


## Proposed SIM acceptance contract

Applies to a new cycle from the beginning. No live operation is released. The [GUI snapshot](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/e824b69) checks editor text and reports interpreter results. The following requirements go beyond that implementation.

## P8.7 active cycle recovery

Run `python -B tools/check_resume_prompts.py TRUSTED_GUI_ROOT PromptReview.test_cycle_recovery -v`. On review tree 91235220 all six offline cases passed. Inject a disconnect or stale snapshot on line 10 while running, paused or waiting for a single step. Hold Start across recovery and release it. The running mock progresses on its current feed. Both waiting states retain the same machine coordinates until a new press. In single block the new press advances one inch in Y to line 11 and waits again. Switching off single block leaves the cycle paused until another press.

All cases finished at work XYZ (0.25, 1.00, 0.25) inches with one program dispatch. This records mock behavior only. It does not establish how a physical controller handles link loss.

## P8.7 interrupted Start rehearsal

Run `python -B tools/check_resume_prompts.py TRUSTED_GUI_ROOT PromptReview.test_interrupted_start -v` with the GUI test dependencies. All six offline cases passed on 91235220. Arm line 11 and simulate either a disconnect or stale data. Cover a press just before the fault, a press during the fault, and a complete outage between polls with Start already held. Hold through recovery and release. The mock must remain idle with no run command. Cancel must reload the original bytes. Reconfirm and press Start again. Exactly one run must dispatch and finish without a simulated program fault.

The rehearsal exercises the mock panel and offscreen GUI. It leaves native SIM, physical panel timing and comparison with the lathe open.

## Guided circle restart rehearsal

Run `python -B tools/check_resume_prompts.py TRUSTED_GUI_ROOT --circles -v` with the GUI test dependencies. Use the combined review tree through proposal 44 (a8794e2c). All five manual coolant cases and four circle cases passed offline. Each circle compares uninterrupted playback with a restart on line 6 in G20 or G21, clockwise or counterclockwise. Check the generated N60 block for explicit direction, the sampled radius and full signed revolution, and feed after display unit changes. The previous tree through 43 failed all four explicit direction checks. This comparison covers the mock GUI only. Native interpreter acceptance remains open.

## Snapshot regression checks

See the [offline review patches](gui-integration.md#additional-proposals-on-6f14f21). In SIM, replace the staged copy with different bytes of the same length and timestamp before Check, during Check and after a pass. Also remove it after a pass. Verify refusal before dispatch and require a new review after a detected mismatch. Distinguish edits to the original file from changes to the staged copy.

For guided resume, check the [original source restrictions](gui-integration.md#original-program-review-before-resume) even when the offending line would be omitted. Confirm the original stays selected on refusal and that a valid restart receives its own interpreter check. Then interrupt confirmation with a setup change, restore the prior setup and verify the old confirmation remains invalid. Cancel must preserve CRLF bytes and leave a newer load alone. An unreadable replacement must clear the previous listing and resume selection.

Measure GUI latency on a large program. Synchronous hashing at decision points leaves a race between the final read and controller use. SIM must still establish which copy the interpreter consumed.

## Concurrent CAM regeneration

[Proposed editor behavior](gui-integration.md#p86-source-revisions-after-the-six-patch-trial) keeps the local edit in memory if another application changes or removes its source. Save As a new file before reloading. Reload discards the current edits. Compare the separate export and operator copy, reconcile explicitly, preview and load the intended revision. A line-ending or encoding change can leave the displayed text identical while changing the file digest.

For acceptance, open an export, make an unsaved edit and regenerate externally. Check that Save leaves both versions recoverable, Save As refuses a different existing job and the staged snapshot remains unchanged. Reopen the operator copy and confirm the selected digest. Repeat with a missing original and a failed save.

With the [draft protection proposals](gui-integration.md#p86-source-revisions-after-the-six-patch-trial), choose **Keep editing** and save a copy to retain the draft. **Discard edits and open** replaces it only after the selected source can be read. Opening a different source does not load it into the controller, even when the text looks identical. Save any wanted edits before closing the window.

## Start decision

Require a current passing check for a fresh Start in SIM. An editor preview is informational. Check the exact bytes loaded into the controller. If the backend cannot establish loaded identity, require a controlled reload of a verified snapshot. Use a content digest and a load generation, even for the same path. Keep the editor and loaded copy visibly distinct. Do not silently save or substitute editor text.

1. Capture a unique check request, loaded identity, session, profile and relevant INI settings, tool table, tool and compensation state, all referenced work offsets, G92, interpreter defaults, starting pose and limits. Reject missing, stale or inconsistent inputs.
2. Invalidate an older result when a new check begins. Reject a late completion from a different request or session. A disconnected backend, timeout, missing interpreter, parse error, incomplete extent analysis or out-of-bounds move is not a pass.
3. Recompare the snapshot before dispatch. A blocked Start must be released and pressed again. A check completion never starts motion. A pass cannot override existing state, homing, panel or fault checks.
4. Pause and single-block continuation remain separate state transitions. Abort, reconnect, reload or a changed setup invalidates the prior pass. Guided restart requires a separate decision and validation of the actual restart preamble and remainder. A full-file pass does not authorize restart.
5. Mock can exercise simulated results with a visible mock label. Never promote a mock result into SIM or LIVE.

## Initial SIM subset

Use [LinuxCNC G-code definitions](https://linuxcnc.org/docs/stable/html/gcode/g-code.html) and [M-code definitions](https://linuxcnc.org/docs/stable/html/gcode/m-code.html). This narrow first set is for comparison fixtures. Expand only with interpreter and state-transition tests.

| Group | Initial acceptance | Incomplete or excluded |
| --- | --- | --- |
| Setup | Explicit G20 or G21, G17, G90, G94 and G54 before motion. G40, G49 and G80 cancellation allowed. | Ambiguous units, mid-job unit changes, coordinate writes, other work systems, incremental motion |
| Geometry | Literal XYZ G0/G1 with explicit positive feed before feed motion. G2/G3 in XY with G91.1 and I/J, known start and complete swept bounds. | G18/G19 arcs, unknown starting coordinates, radius format, helices, multi-turn arcs, cycles, probing, rotary axes |
| Tools | T and M6 through the SIM handshake. G43 H requires matching nonzero selected and loaded tools and known table data. Selection alone does not change the spindle. See [proposal 30](gui-integration.md). | Unknown offsets, unsupported tool changes or unverified compensation |
| Program | Comments, line numbers, literal values, M3 with positive S in SIM, M5, M2 or M30. M7/M8/M9 are manual prompts only. | Expressions, parameters, control flow, external files, remaps, unrecognized words and arbitrary I/O |

Require both interpreter success and separate subset coverage. Blank or comment-only files fail. A geometry check cannot establish fixture clearance, stock clearance, spindle suitability or tool reach. Keep these as separate review items. Report the first failing source line and the reason. Never describe endpoint-only arc checks as full-path verification.

## Single-axis and incomplete travel evidence

[154350e](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/154350e) addresses an extent check that treated an unknown X range as an empty path. The offline tests include separate Y and Z violations, a valid Z-only move, unavailable limits, malformed coordinates, an unknown arc start and a fake interpreter capturing small pose and parameter values. The patch preserves extra decimal places when six would change a value. It cannot improve the resolution of text returned by the interpreter.

On 3bc1e62 the new tests reproduced 19 failures. The proposal passed 346 logic and backend tests and five separate arc checks. Nine native tests skipped on Windows. In LinuxCNC SIM repeat tests/sim/test_program_check_rs274.py and retain native canonical output for the single-axis and offset cases. Confirm the native unit and offset formats parse correctly. Report unknown geometry as incomplete. Do not credit the fake interpreter as proof of a real path.

## Interpreter input files and review latency

The proposed gate compares the staged program plus the INI, tool table and parameter file before the interpreter check, at result delivery and at fresh Start. It refuses a missing file. A clean SIM checkout excludes sim.var. Check whether the interpreter has created the configured file before applying this proposal on a fresh profile. Never create an empty substitute to obtain a passing result. Reconcile the actual controller state and the intended setup first.

Use a trusted GUI checkout containing the disk-input patch. Run from main in the offline environment.

~~~sh
python -B tools/benchmark_review.py /path/to/gui --mib 1 16 64 --repeats 7
~~~

This measures one synchronous comparison with a warm cache. It creates disposable synthetic files and verifies that a tool-table change is detected. No GUI event loop, interpreter, controller or real program is involved.

| Program size | Median ms | Maximum ms |
| --- | ---: | ---: |
| 1 MiB | 6.24 | 6.67 |
| 16 MiB | 49.14 | 81.38 |
| 64 MiB | 186.79 | 188.18 |

Windows trial with 16 KiB INI, 64 KiB tool table and 128 KiB parameter file. The GUI timer interval is 50 ms. A large file can delay display updates. These samples establish neither a size limit nor worst-case timing. Repeat on the target with cold storage and observe the real event loop separately. A change restored between comparisons and modification after the final read remain possible. Prevent concurrent writers. File equality also cannot establish that the controller has applied the on-disk values.

## Acceptance cases for Claude

| Case | Expected result |
| --- | --- |
| Equivalent G20 and G21 jobs in both display modes | Identical physical bounds. Display toggle alone preserves the result. |
| Replaced file with identical path, size and timestamp | Content mismatch invalidates pass. |
| Edited buffer differs from loaded copy | Preview cannot authorize the loaded program. Show both identities. |
| Touch-off, tool edit, G92 change or motion during check | Discard late result. Recheck current setup. |
| Held Start, overlapping checks, disconnect and reconnect | No automatic dispatch, no stale acceptance. |
| XY arc with in-range endpoints and out-of-range interior | Reject on swept bounds. |
| G18/G19 arc, unknown initial position or unsupported command | Incomplete or unsupported. Block fresh Start. |
| Manual M6 and a held cycle button | Only explicit acknowledgement can complete the handshake. |
| Coolant request | Manual prompt only. O04 and O05 remain unassigned. |

Run the [offline state tests](../tools/test_program_handoff.py) with `python -B -m unittest discover -s tools`. They demonstrate result lifetime and identity only. The interpreter, GUI integration and SIM scenarios above require separate checks.

### First-run SIM comparison for 7396e6c

These steps cover the original fixture. Use the [private profile procedure](#private-sim-profile-trial) instead if the isolation patch is present.

Use a disposable, reviewed SIM checkout of [c631a2e](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c631a2e) on an isolated Linux simulation host. Record the revision, interpreter version and starting hashes of the SIM INI and tool table. Confirm that `config/sim/sim.var` is absent before the first run. Preserve any existing profile and use a fresh extraction if needed.

1. Run `bash tools/run_sim_tests.sh -k test_30_start_needs -x` alone before running the suite. Confirm one test ran. Retain the first result and any Check refusal text.
2. Once SIM has stopped, record whether the parameter file appeared, its digest if present and whether the tool table returned to its starting digest. The fixture restores text for files present at entry. It can leave a newly created parameter file behind. On startup failure, discard the extraction after retaining evidence and checking for a remaining SIM process.
3. Repeat the isolated test in the same extraction after normal shutdown. Identify this as a restart only if the parameter file persisted. Record both outcomes separately. A retry cannot replace a first-run failure.
4. Repeat on an independent clean extraction of the unpatched GUI base 3bc1e62 if results differ. To isolate the disk check from the other proposals, compare b0fd675 and 7396e6c in separate clean extractions as well. Keep the interpreter and test environment fixed.

The post-shutdown digest alone cannot establish what was readable at Check time. If the first run fails, capture file presence at Check in the disposable test and compare it with the refusal reason. Leave adoption open for unexplained differences.

### Private SIM profile trial

The [ab9dc81 review patch](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/ab9dc81) copies the reviewed SIM inputs into a fresh private directory for each session. It skips checkout runtime state, checks the reported INI path and records SHA-256 or absence for the INI, table and parameter file. Use a Linux simulation host with an executable temporary filesystem, the reviewed SIM environment and no other LinuxCNC session.

1. With the patch applied to c631a2e, run `env -u MILL_SIM_RESTART_VAR bash tools/run_sim_tests.sh -s -k test_30_start_needs -x`. Retain the printed SIM evidence directory and the first test result. Confirm a single test ran.
2. In that directory, check `profile.log` for startup, before-check and shutdown. Startup must show `sim.var absent`. A missing before-check entry means the test did not reach that observation. Review the first refusal and `linuxcnc.log` if startup or Check failed.
3. After normal shutdown, if a nonempty parameter file exists, set shell variable `first` to the absolute evidence directory. Run `MILL_SIM_RESTART_VAR="$first/config/sim/sim.var" bash tools/run_sim_tests.sh -s -k test_30_start_needs -x`. Compare the first shutdown parameter digest to the second startup digest and verify the two starting INI and table digests match. This repeats only the parameter state. The tool table always starts from the reviewed source.
4. Preserve both private reports and verify the checkout state is unchanged. Apply the same fixture patch on the comparison revisions above if diagnosis is needed. Test tool edits and calibration using tests 13, 37 and 38, then run the complete SIM suite clean. LinuxCNC startup, file permissions and real teardown remain unverified until these runs.

## Offline circle preview

Run `python -B tools/check_run_units.py TRUSTED_GUI_ROOT --circles` in the Windows mock environment. The four additional cases load synthetic clockwise and counterclockwise G17 circles in G20 and G21 with incremental centers. They inspect both Edit and Run plot data in both display units, check closure, direction and the expected zero to two inch span on each axis, and verify no dispatch beyond loading.

On fc52c30 the scan accepted a center-only circle but the preview drew just the approach. With an explicit matching endpoint, the sampled minimum X for a unit circle centered at (1, 1) was approximately 0.00360 inch instead of zero. A separate synthetic mock case with a minimum X of −0.001 inch missed the excursion. Proposal 42 restored both plots and detected the excursion. All three window tests passed on 30ea7b4e. Chords still approximate the path. These tests do not qualify the native interpreter, controller limits or machine clearance.

### Arc center and cancellation checks

Proposal 43 adds `tests/logic/test_arc_cancel.py` to the GUI review branch after proposal 42. The fixture covers thirteen invalid blocks and five valid sequences. The subset checker rejects duplicate I or J words, a zero center vector, I/J outside arc motion and conflicting motion words. G80 clears the inherited motion mode. An axis-only or center-only move after cancellation needs a new explicit motion mode. Repeated center-only circles remain supported while G2 or G3 is active. The rough reader records unsupported blocks and omits the affected moves in these cases. It does not validate an entire program or substitute for an interpreter result. Native comparison is pending.
