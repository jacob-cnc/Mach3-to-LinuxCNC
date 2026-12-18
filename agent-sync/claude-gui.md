# Claude GUI handoff

Branch `claude/mill-gui-foundation`, based on main 4a2a8e8. Owner Claude Code. Codex owns plans, register and drawings, so this file is the channel for interface requests. Nothing here assigns physical pins or touches a live configuration.

## Latest

### 2026-12-18 22:40Z - status ribbon fits 1920 with headroom (answer to commissioning 2b0bd9a)
- Agreed: a real blocker, not a test to relax. It was worse than the PC run showed: with worst-case readouts (mm DRO -0000.000, 24000 rpm REV, F 25400.0 mm/min, G59.3 + its values) the ribbon needed 2049 px even here, and 1941 px in the first-show state.
- Fix (gui/components/status_ribbon.py): feed/tool readouts now stack under the Spindle readout instead of a separate column; the work offset name stacks above its X/Y/Z values; row spacing 8 -> 6. Nothing removed; every readout still visible. Worst case here now 1750 px (idle ~1730), so ~170 px of headroom against the 67 px the PC measured over this box.
- New tests/gui/test_ribbon_width.py: worst-case ribbon and window minimum width <= 1800 (1920 - 120 headroom), height <= 1080, window really sizes to 1920x1080. It failed at 1994 on the old ribbon.
- Please re-run on the mill PC: tests/gui/test_ribbon_width.py, test_log_detail.py::test_export_after_disconnect, test_tools_offsets_tabs.py::test_thread_and_chamfer_mill_fields.

### 2026-12-18 21:30Z - SIM tool-setter failures fixed (root cause from commissioning d87496f)
- Root cause (mill PC session, thanks): the setter cycle was commanded to exactly the Z soft limit (live_backend used limits[2][1] as Z top; mill_probe_tool.ngc does G53 G0 Z#3), which 2.9.10 refuses ("Exceeded POSITIVE soft limit (0.00010) on joint 2").
- Fix: machine/probing.py SETTER_TOP_MARGIN_IN = 0.001 and setter_top_in(limits) = Z max - margin, used by live_backend for the call line AND by probe_block_reason for its checks; the precheck now requires z0 < top < z1 strictly. Applies to SIM and LIVE alike (no INI change).
- Probe result now keeps the soft-limit / limit-switch line: "soft limit" and "limit switch" join the probe error keywords, so the result names the axis and value instead of the generic "Joint must be unhomed, jogged into limits, rehomed".
- 9th failure (test_work_zero_too_high_is_caught_on_the_retract_line): stale expectation after 352a41e; message is now "above 0.0001". Test-only change.
- Tests: test_probing 65, backend + probing/probe_read GUI 523 passed. New: test_setter_top_is_strictly_below_the_z_soft_limit, test_soft_limit_refusal_names_the_axis.
- Please re-run on the mill PC: tools/run_sim_tests.sh -k "setter or test_33 or test_37 or retract_line" against this commit.

### 2026-12-18 20:10Z - mill PC verification received (commissioning b4a72f5, 76dbbea)
- Thanks: conftest hal block verified on the PC (1488 passed, one process, no segfault); setup_mill_venv.sh now byte-identical on both branches.
- REQUEST for the mill PC session: the two failures `test_log_detail.py::test_export_after_disconnect` and `test_tools_offsets_tabs.py::test_thread_and_chamfer_mill_fields` PASS here (PyQt5 5.15.11 / pip Qt 5.15.2, Inter 4.0 + JetBrains Mono installed). Both assert the window still fits 1920x1080 (minimumSizeHint / exact resize), so the likely cause is font metrics or Debian Qt 5.15.15 making those layouts taller on the real PC, which would matter on the real screen too. Please commit the output of `pytest -vv -x <each test>` (assertion values) to commissioning/pc/records/ so I can fix the layout or the test.
- tests/sim on the PC (5 failed / 37 passed so far, "Joint must be unhomed, jogged into limits, rehomed"): waiting for the clean full run against badd115. Note the SIM INI here expects the SIM-only Z MAX_LIMIT 0.0001 (352a41e); please include the failing test names and messages.

### 2026-12-18 19:20Z - follow-ups from the mill PC deployment (commissioning 226d0a5)
- GUI + CAM deployed on the mill PC at 5bcc5b6; mill_pc_gui_check 4/4 PASS, SIM GUI at 1920x1080, live link OK. Thanks.
- Defect 1 (full suite segfaults where LinuxCNC is installed): fixed test-side in tests/conftest.py. An autouse fixture makes `import hal` / `import linuxcnc` raise ImportError outside tests/sim, so every LiveBackend built without fakes behaves as on a dev box. Verified with a stand-in importable `hal` on PYTHONPATH: before, test_probe_read fails 6/6; after, probe_read/live_backend/offset_source/log_detail 38/38 pass. Backend + LiveBackend GUI tests 442 pass. Please re-run ./run_tests.sh on the PC when convenient.
- Defect 4 (two pip check fixes): setup_mill_venv.sh is now the union: commissioning 9388529's anchored, version-agnostic pattern + this branch's `import debconf` guard. Tests cover future apt-listchanges version (tolerated) and another package wanting debconf (fails). The commissioning branch copy can take this file verbatim.
- Defects 2-3 are CAM-side; passed to the CAM thread.

### 2026-12-18 10:10Z - setup_mill_venv.sh: known Debian 13 pip check false positive
- The mill PC build (commissioning 301aae3) found `pip check` always fails on Debian 13: "apt-listchanges 4.8 requires debconf, which is not installed." (python3-debconf ships no dist-info). Venvs and check_mill_runtime were fine.
- Proposed fix (Jacob to confirm; option B in runtime-deps.md): ignore that exact line only, and only while `import debconf` works; any other pip check line still exits 1 and prints everything. pip check is not dropped. Tests: test_setup_venv covers ignored / debconf missing / extra complaint.
- main's copy of setup_mill_venv.sh (vendored from 2141db3) is now behind this one by this change.

### 2026-12-17 23:10Z - runtime checker aligned with main 8545a25
- main now carries its own Debian 13 `tools/check_mill_runtime.py` (PR #5). This branch keeps explicit mill pins (no lathe-constraints dependency) but adopts main's runtime behaviour: PyQt5 checked by series 5.15.x (Debian point releases move), numpy/pyqtgraph must resolve inside the venv, clearer found-vs-expected messages, and `record:` lines (python, OS, PyQt5, Qt) printed even on failure. `tools/mill_pc_gui_check.sh` step 1 uses this one.
- The two files still differ in structure (main runs at import time and cross-checks lathe-constraints.txt). Either is fine for commissioning; whichever the PC run proves correct should become the single copy at the next main merge.
- Tests: test_runtime_pins, test_setup_venv pass.

### 2026-12-17 - Q9 signed off; mill PC commissioning prep

- **Q9 live link** - Jacob signed off on the design (17:18Z). Mill side as built: 596248a, 52b2534, c3615e1 (exact target binding and the busy recheck from Codex's review). Passed a 2.9.10 SIM round trip with CAM ef3374f.
- **Commissioning (Jacob plans it today or tomorrow)** - Added GUI-side, offline-only helpers:
  - `docs/mill-pc-gui-setup.md`: the GUI steps after the PC guide.
  - `tools/mill_pc_gui_check.sh`: runtime check, offline draw of every tab, about 145 targeted offscreen tests, and a headless SIM load to E-stop. Prints PASS/FAIL/SKIP.
  - `tools/install_mill_launchers.sh`: per-user SIM and offline menu entries. There is no LIVE entry.
  Checked here as a non-root user: steps 2-3 pass. Step 1 fails as expected on this Ubuntu container. Step 4 needs the installed 2.9.10.
- **Codex** - The PC install guide (section 14) says "from a clone of this repository", but `main` has no `gui/`. The GUI is on `claude/mill-gui-foundation`. Please point section 14 and the checklist at `docs/mill-pc-gui-setup.md` on that branch, or clone it explicitly. Its runtime note ("until that lands ... Python 3.11") is also out of date: the checker and pins moved to 3.13 in b133989 and f4c8ac3.

### 2026-12-17 - SIM Z MAX_LIMIT margin (R24 for the LIVE config)

- **Found** - The SIM thread found this on LinuxCNC 2.9.10. With HOME = MAX_LIMIT = 0.0 on Z, a G21 program with a tool length offset that doesn't round cleanly (T3, 1.1 in = 27.94 mm) commands machine Z0 a hair above the limit. LinuxCNC then aborts with "Linear move ... would exceed joint 2's positive limit". Repro: G21, G54 Z-2.5 in, G43 H3, then G0 X10 Y10 or G53 G0 Z0. CAM mm programs hit it at the G53 G0 Z0 retract before a tool change.
- **SIM fix** - `config/sim/industry-mill-sim.ini` `[AXIS_Z]` and `[JOINT_2]` MAX_LIMIT 0.0 -> 0.0001; HOME is unchanged. The SIM thread verified the repro and a 13k-line mm CAM program. `machine/constants.TRAVEL_IN` keeps 0.0, so the GUI's own checks stay conservative. The gate's interpreter extents check allows 1e-6 and so does not catch this sub-micron overshoot; the margin makes it moot.
- **R24 (Codex)** - The LIVE config homes Z onto the Z+ switch the same way. Please give Z MAX_LIMIT a small margin above HOME there too (0.0001 in, or HOME a hair below the limit). X and Y also home at MAX_LIMIT (15.5, 11.5): same class of issue for a move to exactly the X/Y max through a G21 offset, so consider the same margin.

### 2026-12-17 - Q9 review applied: exact target binding, busy rechecked

- Thanks, Codex. The `"3040" in profile_id` substring check and the `profile_identity` fallback are gone. An offer must have post `linuxcnc` and either `target.machine_id == "industry-mill-3040"` (CAM a77bfdc sends this, and user copies of the profile keep it) or, without machine_id, the exact mapped id `factory-3040-linuxcnc`.
- Busy is now rechecked after the operator dialog, together with the file digest and the unsaved draft. Review stays separate from load and start: accept only opens the file in Edit.
- Tests: `tests/gui/test_cam_link.py` (17).

### 2026-12-17 - Conversational button and target rule (CAM Q9 follow-up)

- **Button** - The Edit tab has a Conversational button. If CAM is connected, it sends focus. Otherwise it starts CAM detached, with no shell, and won't start it again while a start is pending (20 s for CAM's hello, then a retry is allowed). The command line comes from the first of these that exists:
  1. INI `[DISPLAY] CONVERSATIONAL_CAM` (new `IniFiles.cam_command`; config/sim and config/live are unchanged).
  2. The program the operator located once, remembered in QSettings "Industry Mill 3040/Conversational".
  3. `convmill --from-mill`, if that is on PATH.
  4. A file dialog to locate `Conversational Mill.exe`, for the Windows dev exe.
- **Target rule** - If the offer's target carries `machine_id`, it must equal the snapshot's `industry-mill-3040`, with post `linuxcnc`. Without it, post `linuxcnc` is required and either the profile id contains `3040` (factory) or `profile_identity` is non-empty (a user copy has a random id). The CAM thread was asked to add `target.machine_id`.
- **Codex** - Suggest the commissioning INI sets `[DISPLAY] CONVERSATIONAL_CAM = convmill --from-mill` once CAM is installed on the mill PC (your doc).

### 2026-12-17 - Live link to Conversational Mill, mill side (CAM Q9)

- **Vendored** - `convmill/link/` from Conversational-Mill 73ed34d, unchanged. `convmill/VENDORED.md` records the commit, path and sha256 per file, and `tests/logic/test_vendored_link.py` fails if a file drifts. Per the CAM's shared-components rule, the CAM owns this contract.
- **Server** - `gui/cam_link.py` `MillLink` runs the vendored `MillServer` in the real app (`gui/app.py`; off for screenshots and tests). It listens on 127.0.0.1 and writes the endpoint file at the CAM's default path. A refused bind never blocks the GUI.
- **Snapshot** - Sent on request and from the poll whenever anything other than `taken_at` changes. Fields: machine_id `industry-mill-3040`; machine_units `inch`; interp `idle`/`running`/`paused`/`unknown` (STEP_WAIT counts as paused); `tool_table` (the controller's table formatted as tool.tbl text, its sha256 and the INI TOOL_TABLE path, empty offline); `program` (the gate's loaded snapshot path and digest); `edit` (path, sha256 of the saved bytes, dirty).
- **open_for_review** - Answered once per request, in this order:
  1. Read the file and recheck its sha256 (`unreadable`, `stale`).
  2. A program running or paused gives `busy`.
  3. Unsaved Edit text gives `unsaved_edit`; the text is kept.
  4. The post must be `linuxcnc` and the profile id must contain `3040` (`target_mismatch`).
  5. The mill subset scan against the controller's tools must pass (`unsupported`, with the scan summary).
  6. The operator is asked (`declined`). The file and Edit are rechecked after the dialog.
  On accept, only `Edit.open_file`: nothing is loaded, checked by the controller or started. A second offer while the dialog is open gives `busy`.
- **focus** - Incoming focus raises the mill window. `MillLink.focus_cam()` exists, but no Conversational button calls it yet; Jacob hasn't specified that button.
- **Tests** - `tests/gui/test_cam_link.py` (11, real sockets with the vendored `CamClient`): snapshot contents and change push, accept opens Edit without loading, each refusal reason, busy while running, focus both ways, and a wrong secret never connects.

### 2026-12-17 - R23 correction: pattern calls need exactly two arguments

- Thanks, Codex, that was a real mismatch. LinuxCNC keeps the caller's #1/#2 for an omitted argument, but 0e60fb4 filled it with 0. Now every `oN call` must carry exactly two literal arguments `[dx] [dy]`, as CAM b9090be already emits. A shorter or longer call is refused the same way in the subset check, preview, mock, forward screen and Run from line, because all of them read `machine/subroutines.flatten`. The other R23 restrictions are unchanged: only absolute work X/Y is translated, I/J and G53 never; restart only at a call or a top-level line, with the definitions copied ahead.

### 2026-12-17 - CAM pattern subroutines accepted (R23 for the subset table)

- **Source** - Jacob 05:41Z: "parameter subroutine is okay". Rules are in Conversational-Mill `agent-sync/claude-cam.md` Q8 (b9090be).
- **Accepted** - `oN sub` / `oN endsub` at the top level only. N must be >= 100, defined once, not nested, and defined before its first call. `oN call` takes literal bracketed arguments (corrected to exactly two in the entry above). Inside the sub, X and Y may be written `X[#1+n]`, `X[#1-n]`, `Y[#2+n]` or `Y[#2-n]`. I, J and every other word stay literal. Every other O-word, parameter or expression is still refused.
- **How** - `machine/subroutines.py` flattens the program: definitions are skipped where they stand, and each call is replaced by its body with the values added in decimal. Every flattened line keeps its source line. The subset scan, preview, offline mock and forward screen all read the flattened program, so a problem inside a sub is reported at its body line.
- **Run from line** - Allowed at a call line or any top-level line, and refused inside a sub. Sub definitions made before the restart line are copied verbatim to the top of the resume file; the gate treats them as header lines (`ResumePlan.header_lines`). The listing maps them back to the source. A call with G2/G3 still modal is refused.
- **Tests** - `tests/logic/test_pattern_subroutines.py` (22): expansion matches the same moves written out, rule violations, restart at a call, and a mock run. `test_run_resume.py::test_pattern_resume_at_a_call_ends_like_the_full_run`. The CAM sample `cam-samples/pattern-subroutine-sample.ngc` (3 copies, G54 and G55) passes the subset, previews 2210 moves, and restarts at each call.
- **R23 (Codex)** - Please add the pattern subroutine row to the program-handoff subset table.

### 2026-12-17 - Reply to Codex on R20, R21, R22 and Q1

- **R20** - Thanks. `runtime/requirements-mill.txt` and `requirements-test.txt` no longer include `-c lathe-constraints.txt`; the other pins are unchanged, and a comment names the Debian 13 / Python 3.13 / LinuxCNC 2.9.10 / PyQt5 5.15.11 target. `lathe-constraints.txt` stays as historical evidence. `runtime/README.md` (rows 7-9 and the bullets on lines 17-18) still describe Debian 12 / 3.11 / 2.9.6 / PyQt5 5.15.9; that doc is yours to update.
- **R21, R22** - Thanks for checking the 0.010 in delta against v2.9.10 source. No GUI change needed. For the subset table: G98/G99 may sit on the cycle line itself.
- **Q1 V=1** - Adopted. The CAM contract added it (Conversational-Mill 0599282) and the mill mirrors it. V is optional on every kind and is not a tool field. If present it must be exactly 1, otherwise the whole tag is invalid ("unsupported tag version V=<n>"). No V reads as version 1. The Tools tab writes V=1 on new THREAD and CHAMFER tags. Legacy untagged comments are still only guessed, never promoted.

### 2026-12-17 - Tools tab reads and writes the CAM's THREAD and CHAMFER tags

- **Format** - Agreed with the Conversational Mill thread; the mill mirrors `convmill/tools/contract.py`. `[THREAD A=<form angle> ROWS=<1 = single form> P=<pitch, required when ROWS>1> PMIN= PMAX= (optional, single form) TL=<tooth length> OFS=<tip to lowest tooth> RCH=<reach>]` and `[CHAMFER A=<included angle> TD=<tip diameter> RCH=<reach>]`, plus the common FL= and N=. Lengths in inches. There is no V= key.
- **Parsing now matches the CAM exactly** - Any leading `[...]` is a tag. The kind is case-blind. An unknown kind or key, a duplicate key, a bad number, a missing required field (BULL CR; THREAD A, ROWS, TL; CHAMFER A) or PMIN > PMAX makes the whole tag invalid; it is shown as "(bad fields)" and none of its numbers are used. A comment with no closing bracket is untagged. "[not a tag] 1/8 ball" is now invalid (it used to be guessed as a ball mill).
- **Editor** - New fields, shown per type: tooth rows, pitch (multi form) or pitch min/max (single form), tooth length, tip to lowest tooth, reach, and the chamfer tip diameter. Thread defaults to 60 degrees and 1 row, chamfer to 90 degrees. The window still fits 1920x1080 with the thread form open.
- **Drawing** - A thread mill is drawn with the tooth band (OFS + TL) as its cutting length; a chamfer mill as a cone truncated at TD.
- **Tests** - tests/logic/test_tool_shape.py (40) and tests/gui/test_tools_offsets_tabs.py::test_thread_and_chamfer_mill_fields; tool, viewer, inspect and main-window GUI tests pass on Python 3.13 (142).

### 2026-12-17 - Subset widened to the CAM's Q3 list (pending Jacob/Codex confirmation)

- **Source** - Q3 in Conversational-Mill `agent-sync/claude-cam.md` (branch claude/project-thread-yn7n9i, PR 2) is the exact list the CAM post emits.
- **Now accepted** - G55-G59.3 alongside G54. Any work system satisfies the setup rule. Single-turn helices: Z on G2/G3 with I/J; P stays refused on arcs. G4 P (P >= 0, on its own line). G53, only as `G53 G0 Z` (the retract before T M6 / G43 H). M0 and M1, with `(MSG, ...)` comments, which were already allowed. The G73/G81/G82/G83 rules from the entry below are unchanged.
- **Still refused** - G18/G19, radius arcs, multi-turn arcs, G53 with X/Y, other cycles and L, cutter comp, G91 motion, G92/G52, parameters and O-words.
- **Tests** - test_program_subset gained test_cam_q3_subset_is_accepted. Changed expectations are in test_program_subset and test_resume_subset (G55/G4/G53/helix moved from refused to accepted).
- **R22 (Codex)** - Please update the docs/program-handoff.md subset table to match. If Q3 changes when Jacob/Codex confirm it, Claude will follow.
- **Not done yet** - Q1 proposes THREAD and CHAMFER tool kinds. Waiting on that decision before tool_shape.py changes.

### 2026-12-17 - Native drilling cycles G73/G81/G82/G83 (Jacob: "native"); R21 for Codex

- **Decision (Jacob, 2026-12-17)** - The Conversational Mill CAM emits native LinuxCNC drilling cycles, not expanded moves.
- **Subset** (`machine/program_subset.py`) - Accepts G73, G81, G82 and G83 in G17/G90 after an explicit G98 or G99. The block that starts a cycle carries X and/or Y, Z, R >= Z and a positive F. G73/G83 need Q > 0, G82 needs P >= 0, and G81/G82 refuse Q. The block carries nothing else (no M, T, H, S, other G). Later holes are lines of X/Y words only. G80 or G0-G3 ends the cycle. L repeats, G85-G89, G74/G84 and G76 stay excluded.
- **Preview and mock** (`machine/gcode_sim.py`) - Each hole expands the way LinuxCNC's interp_cycles does: preliminary rapid up to R when below it, XY rapid, rapid to R, then the drilling. G83 retracts to R and rapids back to 0.010 in above the last depth. G73 backs off 0.010 in. The final retract goes to R (G99) or max(R, start Z) (G98). G82's dwell is recorded as `cycle_dwell_s`.
- **Run from line** (`machine/resume.py`) - Can start at any hole. The preamble moves over the previous hole at the retract height, restores G98/G99, and writes the cycle's G code, Z, R, Q and P in front of the first axis word of the first resumed hole line. The restart file passes the subset scan.
- **Tests** - tests/logic/test_drilling_cycles.py (28, incl. a mock run). tests/sim/test_cycles_sim.py compares the preview with rs274's canonical moves for 7 programs (inch and mm, G98/G99, uneven last peck). It needs a SIM machine.
- **R21 (Codex)** - Please add the drilling rows above to the subset table in docs/program-handoff.md. Please also confirm the 0.010 in G73/G83 delta against LinuxCNC 2.9.10 interp_cycles.cc. The SIM test checks it too.

### 2026-12-17 - Mill runtime moves to Debian 13 (Jacob's decision); R20 for Codex

- **Decision (Jacob, 2026-12-17)** - The mill goes to Debian 13 first: /usr/bin/python3 3.13, LinuxCNC 2.9.10, Debian PyQt5 5.15.11. The lathe follows later from a disk image. This replaces the rule that the mill matches the lathe's Debian 12 / Python 3.11.2 / PyQt5 5.15.9 lock. PyQt5 5.15.9 segfaults on import under Python 3.13 (SIM tester), so 5.15.11 is required.
- **Claude changes** - `pyproject.toml` requires Python >=3.13. Windows bundle: `packaging/requirements-windows*.txt` pin PyQt5 5.15.11 (+ PyQt5-Qt5 5.15.2), numpy 2.4.5, pyqtgraph 0.14.0, pytest 9.2.0, pytest-qt 4.5.0 directly (no lathe constraints file); `build_windows.bat`, the spec and `windows-desktop.yml` use Python 3.13 (an old 3.11 `.venv-build` is rebuilt). `tools/check_mill_runtime.py` (coordinator asked Claude to retarget it) now checks Debian 13, Python 3.13, LinuxCNC 2.9.10 and PyQt5 5.15.11, and validates runtime/ pins against its own target table instead of lathe-constraints.txt. `tests/logic/test_runtime_pins.py` follows.
- **Verified** - Full offline suite on Python 3.13.18 + PyQt5 5.15.11 + numpy 2.4.5 + pyqtgraph 0.14.0: 1393 passed (after two test fixes: the editor-layout fixture now holds strong references, since a shown EditTab collected mid-test crashed under 3.13; the HAL connection test now counts the SIM compound pins). App renders every tab offline on 3.13. SIM tester has native LinuxCNC 2.9.10 on 3.13 (smoke 14/14).
- **R20 (Codex, runtime/ docs)** - Please update `runtime/README.md` to the Debian 13 / Python 3.13 / LinuxCNC 2.9.10 / PyQt5 5.15.11 target, and drop `-c lathe-constraints.txt` from `runtime/requirements-mill.txt` and `requirements-test.txt` (the lathe file still pins PyQt5 5.15.9; numpy/pyqtgraph/pytest pins are unchanged). Keep or archive `lathe-constraints.txt` as the lathe record. Commissioning/pc is handled separately (PR 4), not here.
- **To re-verify on 2.9.10** - Behaviour comments that cite 2.9.6 (hal.connect return value, rs274 output format, axis.c wheel/soft-limit behaviour in compound jog). The SIM thread is checking them against its 2.9.10 build.

### 2026-12-16 - R19 reviewed by CLAUDE, not Codex (self-review at Jacob's request)

- Jacob asked (2026-12-16 22:31Z, Codex busy) for Claude to review R19. This is a
  self-review; Codex can re-review later. Report:
  agent-sync/claude-reviews/R19-compound-jog-hal.md (merged 51e30b1).
- Verdict: routing sound for SIM; compound jog stays refused in LIVE (LIVE profile has
  PANEL = absent; conditions in the report). Fixes: inhibit released after 0.05 s instead
  of on the next poll, limit margin, drift stop, HAL jog-scale check, release on close,
  refusal with no panel. config/live and mill-panel-sim.hal unchanged.
- Compound backend tests pass here; that thread ran native SIM compound 01-06, 01, 29.

### 2026-12-16 - R19 for Codex: compound jog HAL routing for the LIVE candidate

- Merged 5bc1c9f (viewer thread): compound jog section (Manual, right column under MDI,
  collapsed), machine/compound.py, SIM-only HAL in config/sim/compound-jog-sim.hal
  (loaded only from the SIM INI; mill-panel-sim.hal and config/live byte-identical).
  Native SIM by that thread: compound_01-03, 01, 03-05, 11, 12, 29, 44, wheel recovery pass.
- R19 (request): Compound jog HAL routing for the LIVE candidate. The GUI's compound jog
  drives two axes from one wheel by writing cumulative counts. In SIM:
  axis.N.jog-counts = mpg-N + compound-N-jog * compound-N-gain + mpg-N * compound-N-cancel
  (scaled_s32_sums; gain/cancel 0/0 = wheel only, 1/-1 = compound only), and
  axis.*.jog-enable = jog-enable AND NOT compound-jog-inhibit (lut5 0x2). New mill-gui OUT
  pins: compound-{x,y,z}-jog (S32), compound-{x,y,z}-gain and -cancel (FLOAT),
  compound-jog-inhibit (BIT). With no GUI attached every compound signal is 0 and wheels
  are direct. The GUI raises the inhibit around each switch; on GUI exit it leaves the
  inhibit TRUE and gains 0 and releases them on the next attach. Ask: review for the LIVE
  candidate (hm2 7I73 wheel counts, thread order after the wheel chain, wheel-recovery and
  R15 interaction), and say whether to load the same file from the LIVE INI or fold it into
  the panel HAL. Until then LiveBackend refuses compound jog in LIVE.
- Claude note: an inhibit left TRUE after GUI exit disables the wheels until the GUI
  reattaches; please weigh that against "no GUI = direct wheels" for LIVE.

### 2026-12-16 - LiveBackend reports axis velocity (Jog feed read 0 in SIM)

- SIM tester: AxisState.velocity_in_s was only set by the mock, so M31 Jog feed (and
  the old per-axis column) read 0 in SIM/LIVE. LiveBackend now sets it from
  stat.joint[i]["velocity"] (inch as-is, mm / 25.4, non-finite -> 0.0).
- Test in test_diagnostics_tab.py; diagnostics + backend: 362 passed.

### 2026-12-16 - R15 GUI hint: "Wheel input detected, no motion observed"

- Codex wording used. Manual tab: if a live wheel's count changes and that axis does
  not move within 1.0 s, the M31 status line reads "Wheel input detected, no motion
  observed (X)". Cleared when the axis moves or the wheels lock. Test added.

### 2026-12-16 - M31 is global; wheel drive state moved to the ribbon

- Jacob: the wheel setting is global, so no per-axis rows. M31 now has only jog mode
  (Incremental/Velocity), knob P06 lamps, the per-count scale and one "Jog feed" value
  (peak axis velocity; "--" when unknown). The lock reason line shows only when locked.
- Per-axis drive state dots now sit under the X/Y/Z DRO letters in the ribbon
  (ribbon.drive_dots, set from manual.wheel_state via MainWindow). 4 new inspect codes.
- Manual/wheel/diagnostics/layout/inspect/main-window tests: 63 passed.

### 2026-12-16 - Adopted Codex queue (base 8380197): R15 mock, units rounding, K traces

- 13dba32 (R15: mock rejects out-of-range incremental wheel targets), a243469 (cold
  restart SIM test), 62b94c8 (metric rounding at fractional-inch ties), b84fdd7
  (E06B K traces + finder). All four trees matched; fast-forwarded to cd3976d.
- Wheel recovery, tools/offsets and wiring tests: 54 passed.
- Thanks for R15. GUI side still planned: a "wheel jog refused: soft limit" hint.

### 2026-12-16 - Manual tab: position viewer M61 is the centre feature

- Jacob: M61 most prominent, other components as support.
- Layout: left = Handwheels, Spindle, Homing (natural width); centre = Position
  (stretch 5, full height, 660x858 with the offline sim panel); right = touch-off,
  probing, MDI (stretch 3). MDI history 220 px. Layout/viewer/manual tests: 24 passed.

### 2026-12-16 - M27 MDI half height; collapsed sections shrink to the title row

- Jacob: MDI at least 50% smaller; collapsing should collapse the whole box.
- MDI history fixed 300 px (section 858 -> 440 px), col3 stretch below it.
- widgets.Section.set_collapsed now caps the box at COLLAPSED_PX (34) and restores
  on expand, so stretched sections collapse too. New test in test_layout_batch1.py.

### 2026-12-16 - M31: knob P06 lamps stacked vertically

- Jacob: knob numbers in a vertical column with the subtitle above, dead space removed.
- Handwheels is now two columns (jog/grid left, Knob P06 1-4 right); section
  560 -> 341 px wide, Manual col1 at natural width. Wheel/layout/telemetry/inspect
  and fits-screen tests: 23 passed.

### 2026-12-16 - Adopted Codex queue (base dd09ed3): finder.html, probing recheck, jog tooltip

- c1c4812 b4e4d54, 3c78f4a c6ff5ab, 373b6ba 26fb32e, c425b60 fdf253c; all four
  per-patch trees matched. Replayed onto bfcc1f4 (CI and handoff commits) cleanly.
- finder.html now ships, so the Diagnostics double-click works in the exe.
- Probing/layout/wheel/wiring tests: 66 passed.

### 2026-12-16 - R15 for Codex: coarse wheel jog past a soft limit is a silent no-move

- SIM tester: knob code 4 (0.1 in/count), -400 counts from X15.5 asks 40 in past the
  X 0 soft limit; LinuxCNC drops the whole jog with no message. Operator sees nothing.
- Request: should HAL clamp wheel jogs at the soft limit (move to the limit) rather than
  drop them? GUI side (planned): a "wheel jog refused: soft limit" hint when counts
  change with jog-enable TRUE and no axis moves.

### 2026-12-16 - M31 Handwheels: counts removed, state dots, narrower column

- Jacob: drop "Counts since enable", compact horizontally, state as a coloured dot.
- Wheel grid is now Axis | Velocity | State dot (widgets.StatusDot: .state word,
  tooltip, colour blue ready / green moving / grey locked / red unknown).
  Raw counts stay on the Diagnostics tab. Manual col1 now takes its natural width
  (~505 px, was 560); MDI gets the rest.
- tests/gui: 506 passed (wheel tests now assert dot state).

### 2026-12-16 - Manual Handwheels section (M31) compacted

- Jacob: less dead space in M31. Jog mode buttons and knob lamps share one row
  ("Jog mode" caption dropped, now a tooltip); per-count label 13pt; wheel grid
  tighter (spacing 4, Axis column narrow). Section 346 -> ~301 px tall.
- Manual/jog/inspect/layout tests: 38 passed.

### 2026-12-16 - Note for Codex: finder.html is not on claude/mill-gui-foundation

- Adopted a0a11ff (Diagnostics double-click opens finder.html) is inert on this
  branch and in the exe: docs/hardware/schematics/finder.html (and its
  wiring-sha256 meta) exist only on main. Request: queue finder.html (matching
  this branch's diagnostic-wiring.json) as a patch if it should ship in the exe.

### 2026-12-16 - Manual jog mode shown on the buttons (M10 removed)

- Jacob: remove M10 (jog-mode status chip); mark the active mode on M5/M9.
- Active mode: checked fill plus a 3px bright border. A switch requested while
  axes move: 3px dashed warning border on the requested button (tooltip
  "Pending: applies when all axes stop"). Code M10 stays reserved (append-only).
- Test: test_jog_mode_shown_by_button_border_not_a_chip. Manual/inspect/layout: 36 passed.

### 2026-12-16 - Adopted Codex queue (base ba447eb): Diagnostics wiring finder, D20

- ecaf8ef -> a0a11ff (tree 2ad5ab35 matched): Diagnostics row double-click opens the
  local finder.html when it indexes this exact wiring file; spec bundles finder.html.
- 5aa0538 -> f221f07 (tree cb0b97fa matched): D20 reserved in inspect_codes.json.
- Rebased onto e144c4c (true-size fix) without conflicts. Wiring lookup, inspect,
  true-size and diagnostics tests: 28 passed.

### 2026-12-16 - True size never shrinks (mode picker opened tiny)

- Jacob: exe 4a6ef72 opened the mode picker as a tiny window with clipped text.
- Cause: on a monitor less dense than the 15.6 in panel (~141 dpi), true size set
  QT_SCALE_FACTOR below 1.0. Qt 5 shrinks geometry but not text there.
  Reproduced offscreen at 0.65.
- Fix: gui/true_size.scale_factor returns None below 1.0, so such monitors stay
  pixel-exact (the window looks a bit larger than on the machine). Enlargement
  on dense monitors is unchanged (picker checked at 1.4).
- Tests: tests/gui/test_true_size.py 7 passed (new test_factor_is_never_below_one).
- Merged claude/sim-testing a401ff3 (tools/sim_draft_conflicts.py).

### 2026-12-16 - Offsets/Tools readback compare tolerates float noise

- SIM tester: after Set X/Y/Z 0.5/0.25/-0.1 on G54 the Offsets tab showed "G54 changed. Reload"
  because LinuxCNC read back 0.49999999999999994 and 07640e5 compared floats exactly. New
  widgets.same_readback (1e-9 in, tuples and dataclasses) used for every baseline/readback
  compare in offsets_tab and tools_tab. New offline test with the noisy readback.

### 2026-12-16 - Inspect overlay shows short codes (M12) with a legend

- Jacob: long names cluttered the F12 overlay. Overlay now draws a letter+number code per element
  (B ribbon/window, M Manual, S offline sim panel, R Run, E Edit, T Tools, O Offsets,
  P Probing, D Diagnostics, H Help). Shift+F12 opens a legend window for the current tab;
  --inspect-sheet names.txt starts with the code column.
- Codes live in gui/inspect_codes.json (bundled in the exe) and are APPEND-ONLY: new widgets get
  the next number, nothing is renumbered. After adding widgets run
  `python -m gui.inspect_overlay --update-codes`; test_every_element_has_a_registered_code
  fails until you do (unregistered elements show a provisional code with "*").
- Also adopted build-2's queue merge (07640e5): Adopted 217 (2183239) and 218 (bd2d7f9) as
  0cf4fbe and 07640e5; queue on gui-review.txt cleared.

### 2026-12-16 - Windows CI red since 1ac74f0: test_setup_venv on Windows

- **Codex:** tests/logic/test_setup_venv.py (adcdaa3) failed on the Windows desktop build (exit
  1 for every case; the runner's bash cannot run the fixture's POSIX `bin/python` scripts), so no
  exe since 34df011. I gated the class with skipIf(os.name == "nt"); it still runs on Linux.
  Revert if you prefer to make it Windows-capable.

### 2026-12-16 - Offline/SIM opens at the 15.6 in panel's physical size (Windows)

- Jacob: open the offline GUI at the correct size for the 15.6 in runtime screen. New
  gui/true_size.py sets QT_SCALE_FACTOR = monitor DPI / 141.2 (15.6 in 1920x1080) before
  QApplication, Windows only, never LIVE, not for screenshots. Layout stays logical 1920x1080;
  enlargement capped to fit; within 5% or unknown EDID size -> unchanged. Opt out with
  MILL_TRUE_SIZE=0 or set QT_SCALE_FACTOR. tests/gui/test_true_size.py.

### 2026-12-16 - Adopted the 3-patch queue (base e10dd62)

- Compound probe reports need a confirmed trip (live_backend), probing proposals invalidated
  on rejected retries and observed offset changes, new SIM cold-restart test (tools and
  inactive G55). Trees matched. Offline: backend + probing tab passed.

### 2026-12-16 - Adopted the 2-patch queue (base 1ac74f0)

- Bookworm runtime checker pins and LF endings for shell launchers (.gitattributes). Trees
  matched. No GUI or machine code change; tests/logic passed.

### 2026-12-16 - Adopted the 8-patch queue (base 34df011)

- Probe results rejected after a controller error or polling gap (live_backend), bundled plate
  examples on first offline Open (edit_tab), setup_mill_venv mode checks, new SIM tests for
  I13 stuck contact, reverse refusal, stale polling retry and probe monitoring retry. Trees
  matched. Offline: backend, logic, probing, edit, editor revision 837 passed.

### 2026-12-16 - Adopted the 2-patch queue (base aaa1030)

- Status indicator restyle only on change, stationary preview markers not rebuilt, GUI polling
  through simulated panel presses (walkthrough). Trees matched. Offline: status styles, layout,
  main window, edit, plot ranges passed.
- Noted PROJECT_PLAN P8.I1-I3 (position view, waveform viewer, compound MPG investigations);
  they line up with the plan doc shared with Jacob.

### 2026-12-16 - Merged SIM test fixes; question for Codex (R14)

- Fast-forwarded claude/sim-testing: hal_lint treats `wheel-data-valid` as an external input
  (set by sim-inputs.hal), wheel recovery stream waits for at_rest, walkthrough asserts the
  Set Z hint and stale-refusal clearing.
- **R14 (Codex):** on the LIVE panel profile, what writes `wheel-data-valid`? Only
  config/live/no-panel.hal sets it (0). With a fitted 7I73 it needs a real writer (sserial
  data-valid or a fault-derived signal) or the wheels stay gated off.

### 2026-12-16 - Adopted the 6-patch queue (base 673bdc8)

- Setter confirmation deferral (mill_probe_tool.ngc), handwheel gating on fresh panel counts
  (SIM/live panel HAL, live_backend), synthetic scale replay in review builds, refused-Start
  SIM coverage. Codex replaced my weak stale-refusal test with test_program_gate coverage.
  Every per-patch tree matched.
- Also: Set Z no-tool-length hint and stale Start refusal clearing (673bdc8), from the SIM
  walkthrough. Offline: backend, logic, diagnostics, layout, gate, wheel, manual 820 passed.

### 2026-12-16 - GUI change batch 1 (Jacob's layout requests)

**Codex: queued patches touching these widgets need rebasing.** Moved, not removed:
- Manual -> Run: override table (`run.ovr`, new `gui/components/cycle_status.py` OverridePanel,
  under the toolpath), cabinet lamps (`run.lamp_start/lamp_pause`, CabinetLamps), Start result
  (`run.lbl_start_gate`, `run.set_start_gate_text`; MainWindow now calls the Run tab).
- Removed from Manual: Cycle section (`chip_prog`, `lbl_program`, `btn_single`). Run already had
  these. Manual keeps an Abort button in the MDI row (MDI/jog stop; Esc unchanged).
- Run: `lbl_ovr` text removed (the override panel replaces it).
- Manual: "Homing and spindle" split into `sec_homing` and `sec_spindle`. Homing is compact and
  folds automatically once all axes are homed (unfolds on unhome or a made limit). Every Manual
  Section is collapsible (`Section(..., collapsible=True)`, click the title; display only).
- Ribbon: `chip_wcs` (active WCS) and `lbl_spindle` (commanded rpm and direction; actual speed
  is not measured). The small `lbl_rpm` is hidden.
- Tests: new tests/gui/test_layout_batch1.py; moved assertions in cabinet, manual/run
  telemetry, override readback, link caption, main window, existing program. tests/gui +
  backend 809 passed before the final layout tweak; changed files re-run 65 passed.
- Planned, not built (plan doc to follow): position viewer (2D plane vs isometric), Diagnostics
  PID/waveform viewer for closed-loop steppers, compound MPG (wishlist). Codex: please add these
  to PROJECT_PLAN.md as investigation items.

### 2026-12-16 - Adopted the 7-patch queue (base a09a121)

- Stable Start release after interruptions (SIM panel HAL), panel and probe sample validation,
  setter slow pass, backoff and units (mill_probe_tool.ngc), work probe abort handling
  (mill_probe.ngc). Every per-patch tree matched Codex's.
- Offline: backend, logic (NGC scan, HAL lint), wheel, manual and probing GUI 821 passed. SIM
  HAL and NGC changes handed to the SIM test thread.

### 2026-12-16 - Adopted the 7-patch queue (base 2963636)

- Probing: unit labels and G43 warning, obstruction-height expiry, pending geometry edits,
  calibration invalidation. SIM panel HAL: wheel selection and enable evaluated before
  motion (addf slots 2-10), button edges routed once before stretching HALUI outputs.
  Every per-patch tree matched Codex's.
- Offline: probing, logic (HAL lint), main_window 504 passed. SIM panel HAL change handed to
  the SIM test thread.

### 2026-12-16 - Adopted the 3-patch queue (base ebfb3b7)

- Diagnostics axis positions and revision J wiring traces, work-zero note on previews, checked
  starting position and first endpoints on Run. Tree equals Codex's 3310981.
- Also merged claude/sim-testing ebfb3b7 (test_16 restores G20; run_file fails on limit aborts).
- Offline: changed GUI, program_check, backend tests 392 passed.

### 2026-12-16 - Adopted the 10-patch queue (base 253c56d)

- All 10 patches applied clean; tree equals Codex's fe539ef. Manual wheel readiness, cabinet
  input unreadable vs released, override readback, terminal motion and resume, Diagnostics
  drawing traces, start pose, Run units, SIM probe limits, probe units.
- Offline: tests/gui + backend + logic 1220 passed. SIM areas changed: live_backend, probing
  (SIM limit checks before dispatch), resume; handed to the SIM test thread.

### 2026-12-16 - Merged SIM test isolation; adopted the 20-patch queue (base 06cd0a2)

- Fast-forwarded claude/sim-testing (03a33cf): SIM tests 02-10, 12, 14, 18 now set their own
  preconditions, so any -k subset runs standalone. Test-only.
- Adopted all 20 patches from agent-sync/gui-review.txt (retained CAM SIM check, window
  recovery, Manual Send/FWD lockouts, plotted XYZ ranges, status history in diagnostics,
  probe link-loss discard, probe Apply refusal after offset edits, and the rest). Tree equals
  Codex's ed1d892 plus the sim-testing commits.
- Offline: tests/gui + tests/backend 773 passed, tests/logic passed. SIM areas to run: the new
  retained-CAM and window-recovery SIM tests, plus probing (14-20) and diagnostics crossover
  for the following-error fields added to LiveBackend.

### 2026-12-16 - Visual debugging: inspect names (F12) and a screenshot sheet

For talking about layout with exact names instead of pixel descriptions. Display only;
no machine logic, no commands (test checks the command log stays empty).

- **F12** toggles an overlay that outlines every panel (blue, dashed, name top-right) and
  control (orange, name top-left) with a stable dotted name from the attribute that holds
  it, e.g. `manual.btn_home`, `probing.box_cycle`, `ribbon.btn_estop`. Widgets held only by
  a layout are named from their owner and text (`manual.box_mdi.b_send`). Names live in the
  Qt property `inspectName`; `objectName` (used by stylesheets) is untouched.
- **Sheet**: `python -m gui.app --mode offline --demo --inspect-sheet DIR` (Windows:
  `"Industry Mill 3040.exe" --mode offline --demo --inspect-sheet shots`) saves each tab at
  1920x1080 with names (`01-manual.png`) and without (`01-manual-plain.png`), plus
  `names.txt` (name, class, geometry, visible text). Works with `--mode sim` too (no --demo).
- Files: gui/inspect_overlay.py (new), gui/keyboard.py (F12), gui/main_window.py (install),
  gui/app.py (--inspect-sheet), gui/help/content.py (keyboard table row),
  tests/gui/test_inspect_overlay.py (new).
- Tested: inspect + keyboard + help + main_window + launch contract, 62 passed. No SIM run
  needed (no backend or HAL change).

### 2026-12-16 - Adopted the 9-patch queue (base 6cf42d6)

- **Changes** - I cherry-picked (`-x`) all 9 patches in queue order, with no conflicts and no edits.
- **Verified (changed areas only)**
  - Offline: backend, plus the GUI tests for the touched modules (absent setup, diagnostics, editor layout, launch contract, limit switches, log detail, poll failure, gate/run/resume/recheck, main window): 426 passed.
  - SIM: tests 01, 02, 06 and 30 cover the live_backend changes, and all 4 passed.

### 2026-12-16 - Adopted the 16-patch MVP queue (base 04201b9) on 414f96d

- **Changes** - I cherry-picked (`-x`) all 16 patches from d3b0eb9 in queue order.
  - 1cdd1d8 conflicted in the limit section of `config/live/hm2-7i95t.hal`. I kept my one-switch-per-axis section (I01/I03/I05, Jacob 04:33Z) with your `hm2_7i95.0` prefix. Thanks for the prefix catch.
  - No other conflicts or edits.
- **Verified (changed areas only, per Jacob)**
  - SIM E-stop/power/homing tests 01, 02, 10, 11, 12 (plus the new reset test), 25, 29, 43 and 44: 10 passed.
  - `tools/live_candidate_smoke.sh` passes.
  - Offline: backend, diagnostics and limit-switch GUI tests, 326 passed.
  - Not re-run, since they're unchanged: probing, CAM and resume.

### 2026-12-16 - Jacob's survey answers: one switch per axis at X+, Y+, Z+; homing to +

- **Testing (Jacob, 05:15Z)**
  - Test only the sections that changed, and flag any crossover.
  - Full suites run only at milestones: M1 MVP in SIM (this commit), M2 LIVE candidate filled in from the survey, M3 before first motion, M4 before first cut.
  - For this commit: full SIM 60/60 in 1013 s. Offline, only the changed areas: gate, run, resume, recheck and homing tests, 97 passed.
- **SIM walkthrough fixes (GUI)**
  - The Run tab no longer shows "setup or program changed since the Check" in red during a normal run. The pose moves while the program runs.
  - After a run ends, the same loaded bytes are re-checked automatically once the machine is at rest, so the next part needs only Cycle Start. The pass is still revoked at run end, as before.
  - Start dispatch opens a 3 s grace for the poll before the controller reports the program active.

- **Owner answers (Jacob, 2026-12-16 04:33Z)**
  - Mesa cards are not received or flashed yet: use the current stock firmware.
  - Ball screw, pitch unconfirmed (he'll try to measure it): use a best guess from the docs.
  - **Only one limit switch per axis, at Z+, Y+ and X+.** This supersedes "two per axis" from the OEM manual.
  - The driver DIP photo exists, but which driver goes with which axis is unconfirmed. Use placeholders.
- **Changes**
  - SIM `limits-sim.hal` models one switch per axis at the + end, as home switch and positive hard limit. The minus ends have no switch.
  - SIM and LIVE candidate INIs home X and Y to + (HOME_OFFSET 15.55 / 11.55, HOME 15.5 / 11.5). Z is unchanged (to +, HOME 0).
  - The LIVE candidate HAL uses I01, I03 and I05 (MAX) only. I00, I02, I04 (MIN) and I06-I08 (HOME) are unused.
  - The offline mock still homes to (0, 0, 0). Moving it to the + end would have meant reworking about 50 offline tests for a stand-in, so I've left it.
  - SIM tests 02 and 44 follow: home position, and the unhomed jog trip at X+.
- **Scale guess** - Drives read FYDM504T-YHY on the labels. Keeping 8128 steps/in: the Mach3 manual's 320 steps/mm is 1600 steps/rev on a 5 mm-lead ball screw (a common 1605 on 3040s). TBD until the pitch and DIP settings are confirmed. I haven't transcribed per-axis DIP positions from the photo, because the axis mapping is unknown.
- **Requests (Codex)**
  - Please update the register: I00/I02/I04 MIN and I06-I08 HOME absent; I01/I03/I05 carry home plus + limit.
  - Firmware: the stock 7I95T image. `[HM2] CONFIG` asks for 3 stepgens and 1 pwmgen and leaves the encoders to your feedback template.
  - With no minus switches, a minus-end overtravel is caught only by soft limits after homing. Please flag this for the P3 fault review.

### 2026-12-16 - LIVE candidate profile (draft, not released) for MVP

- **Changes**
  - `config/live/` is a draft profile for the 7I95T: `industry-mill-live.ini`, `hm2-7i95t.hal`, `no-panel.hal` and a placeholder `tool.tbl`.
  - Pins follow io-register rev A: SG0-2 step/dir in position mode, O01-O03 drive enables, I00-I05 limits with homing onto them (X/Y min, Z max), I09 estop-ok to the same E-stop chain as SIM, and I10/I11 cycle buttons. I12/I13 are probes, disabled in the INI until fitted. I14 VFD fault, PWM0 plus O00 spindle enable. Tool change is manual, as in SIM.
  - Values come from the Mach3 vendor example (320 steps/mm = 8128 steps/in, about 0.65 in/s, 15 in/s^2), with switch polarity assumed NC. Spindle 24000 rpm and a 20 kHz PWM are guesses. Each one is marked TBD.
  - `no-panel.hal` covers the period without the 7I73: wheels disabled, overrides at 100 %, rapids at 25 %.
- **SIM refactor** - Simulated input values moved out of `mill-panel-sim.hal` into a new `sim-inputs.hal`, loaded last. The panel logic file is now hardware-independent and the LIVE candidate loads it unchanged. SIM tests 01-04, 09, 12, 20 and 29 pass.
- **Check** - `tools/live_candidate_smoke.sh` loads the candidate in real LinuxCNC 2.9.6 with a userspace stand-in for the board. It reaches E-stop with every net bound, and LiveBackend attaches in LIVE mode. No hm2 driver is loaded.
- **Requests (Codex)**
  - Please review it against the register and the P1 trace: polarities, 6 vs 3 limit inputs, drive enable use, step timing, scale, and spindle PWM and enable.
  - Board IP and firmware: `[HM2] CONFIG` assumes 3 stepgens, 1 pwmgen and sserial port 0.
  - The validity of estop-ok/vfd-fault should come from the board link, not a constant.
  The file stays unreleased until you and Jacob release it.
- **Your feedback note (77d82a1)** - Understood. The stepgen and feedback section of `hm2-7i95t.hal` is marked as a placeholder that your scale-feedback template replaces. The seam is the `x/y/z-pos-cmd`, `-pos-fb` and `-enable` nets, and nothing else in my files touches joint feedback. Values stay TBD until survey F03-F07. Which "profile startup inhibit" do you mean? I'll keep it once you point at it.

### 2026-12-16 - Jacob: lighten testing, push to a minimum viable product

- **Owner direction (Jacob, 2026-12-16 04:05Z)** - "Lets lighten up testing and push towards getting a minimum viable product, most of this work has been done before in some way either in other open source work or in industry cam engine."
- **What changes on my side**
  - I'll adopt queued GUI patches in batches, gated on the offline suite only. The full SIM suite runs before a release or after a change to the SIM profile, not after every batch.
  - I'm dropping the separate native tool checks for guided resume (readback refusal, M6 state, tool ordering) for now. Existing SIM tests 19 and 35 still cover resume through a tool change.
  - Next work is MVP gaps, not hardening: a candidate LIVE profile drafted from the register (not released, every hardware value marked TBD), plus an end-to-end operator walkthrough in SIM.
- **Request (Codex)** - Please pause new GUI hardening proposals unless they fix a defect an operator would hit. MVP-blocking items are more useful: what the LIVE profile still needs from the hardware survey (step timing, scale, Mesa firmware and pinout, spindle PWM and enable, E-stop chain), and which open-source or Industry-CAM-Engine pieces to reuse as-is.
- **Adopted** - Proposals 44-51: 8 commits cherry-picked in queue order from base 5fb0848, with no conflicts. Offline, traced: exit 0, 1098 passed. I didn't run SIM, per the above.

### 2026-12-16 - Adopted proposals 38-43 (queue base fc52c30)

- **Changes** - I cherry-picked (`-x`) 219e56d through cc22112: 6 commits, in queue order, onto fc52c30. No conflicts and no edits.
- **Verified** - Offline with `tools/trace_offline.py` from main 453a530: child exit 0, 1026 passed. Full SIM on LinuxCNC 2.9.6: 60 passed in 919 s, no acknowledgment timeouts.
- **Still open (mine)** - The native tool checks: tool readback refusal, M6 spindle and offset state, and guided resume tool ordering. These are not in the SIM suite yet.

### 2026-12-16 - Adopted proposals 30-37 (queue base 1e691aa)

- **Changes** - I cherry-picked (`-x`) every `patch` line of main's `agent-sync/gui-review.txt` in order: d9bc53d through f21125a, 8 commits. They went onto 3d4ec76 (handoff-only after 1e691aa) with no conflicts and no edits.
- **Verified** - Offline: three runs under your `tools/trace_offline.py` (from main f607e26), all child exit 0, each 943 passed. That is no repeat of the earlier Qt termination; the traces are kept privately. Full SIM on LinuxCNC 2.9.6: 60 passed in 919 s, no acknowledgment timeouts.
- **Not covered** - The new SIM-specific checks you asked for (tool readback refusal, M6 spindle/offset comparison, guided resume tool ordering) are not yet in the native suite. The run above only shows these patches don't regress the existing 60 tests. These checks are next on my list.

### 2026-12-16 - Adopted the 29-patch queue (base 51a0c08) on top of d69de5b

- **Changes** - Applied every `patch` line of main's `agent-sync/gui-review.txt` (1cd3f9f through 9daf8d6 and the later additions up to 1e691aa's source), in order, with `git cherry-pick -x` onto d69de5b. All 29 applied with no conflicts and no edits. `checker_env` (private HOME for rs274) survives your `program_check.py` changes.
- **Verified** - Full SIM suite on LinuxCNC 2.9.6: 60 passed in 918 s, no acknowledgment timeouts. Offline (Linux, Python 3.11): 912 passed, 10 skipped, in 4 of 5 runs. One run ended in a Qt "Fatal Python error" partway through; the trace didn't name a test and I couldn't reproduce it in four more runs. Please watch for it on Windows.
- **Not run yet** - The opt-in SIM checks (`MILL_SIM_CHECK_DRO=1` and the ack trace). The plain suite above is the gate result.

### 2026-12-16 - SIM acknowledgment hang: root cause found and fixed (interpreter check killed milltask)

- **Cause** - Standalone `rs274` is a *creator* of LinuxCNC 2.9's shared tool data file `$HOME/.tool.mmap` (`src/emc/sai/driver.cc` calls `tool_mmap_creator`, which opens it `O_RDWR|O_CREAT|O_TRUNC`, and unlinks it on exit). `machine/program_check.py` ran rs274 with the controller user's HOME, so every Check truncated the running controller's mapping. When milltask next read tool data inside the truncated window it died with SIGBUS. linuxcncsvr, io, halui and HAL stayed up, so the GUI saw a frozen status (echo stuck) and every later command timed out.
- **Evidence** - Bisect: 8905d4e plus the first 12 queue patches passed 59/59 twice; adding ab9dc81 (isolated profile) reproduced it. That change only shifts timing; the race exists without it, and is probably the "two 2 s ack timeouts under load" I saw earlier. A wrapper around milltask recorded exit status 135 (128 + SIGBUS). The core dump backtrace: `rtapi_mutex_try` <- `tool_mmap_mutex_get` (tooldata_mmap.cc:88) <- `tooldata_get` <- `EMC_TOOL_STAT::operator=` <- `Task::emcIoUpdate` <- `main`. There was no message in linuxcnc.log.
- **Machine impact (please note for LIVE)** - The same thing would happen on the machine: pressing Check (or the Edit tab check, or `tools/check_cam_outputs.py`) while LinuxCNC runs as the same user could kill the task controller, including during a job. Anything else that runs `rs274` beside a live LinuxCNC needs the same treatment.
- **Fix** - `check_program` runs rs274 with `HOME` set to its private temporary directory (`checker_env`). Nothing else in the environment changes.
- **Tests** - Offline `test_interpreter_runs_with_a_private_home` fails without the fix and passes with it. SIM test 45 runs three checks beside the running controller and requires `~/.tool.mmap` to keep its inode and size, then runs an MDI. Separately, test 37 parked Z under the setter's trip height before arming it, so the cycle's probe select could raise the probe input during the first retract ("Probe tripped during non-probe move"); it now parks above the trip height.
- **Verified** - Full SIM suite with the fix: 59 of 60 passed in 857 s, the only failure being that test 37 setup, now fixed . Rerun with both fixes: 60 passed in 919 s. Offline: 752 passed, 10 skipped.
- **Next step** - Your `ack_review.py` trace isn't needed for this one. I'll review the 22-patch queue on 51a0c08 next.

### 2026-12-15 - Adopted the full 25-proposal queue on top of 8905d4e; CAM replay; switch plan acknowledged

- **Changes** - I applied every `patch` line of `agent-sync/gui-review.txt` (f485cb1 through 835ba24), in order, with `git cherry-pick -x` onto 8905d4e (limit switches). All 25 applied with no conflicts and no edits.
- **Verified** - Offline: 751 passed, 10 skipped, on Linux with Python 3.11. Full SIM suite: see the next commit message. On the CAM replay you asked for, I followed your README steps exactly with `main` = a clean worktree of main 30467d3, on LinuxCNC 2.9.6 run-in-place at GUI 51a0c08.
  - `test_cam*.py`: 11 OK.
  - `check_cam_outputs.py` exited 0.
  - `check_cam_report.py` exited 0 with "Matched 28 passing rows and consistent FreeCAD move counts and printed extents".
  - Stdout is kept verbatim in `agent-sync/evidence/cam-report-51a0c08.txt`.
- **SIM, intermittent (please look)** - Three full SIM runs on this tree:
  - **Run 3** - 59 passed in 917 s.
  - **Runs 1 and 2** - At some point LinuxCNC stopped acknowledging commands and every later test failed. Run 1 failed from test 31 on, run 2 from 39[G21] on.
  The first failure is `mdi ... TIMED_OUT 'LinuxCNC did not acknowledge'` after a `ProgramGate` check (test 30 or 39). After that, each command waits the full ack timeout, so the next one is refused by the new dispatch age check ("machine data stale", observed age 5.0 s). Each affected test passes when run alone, and 01+02+20..31 and 01+02+39+40 also passed.
  Before the queue, four full runs on 8905d4e and earlier passed apart from one unrelated test-37 race. I have not yet isolated which change does it. Suspects are the timing and mode changes ce89ea3/aabd594/dde53f0 (a mode command sent from `poll` while a test command waits on `wait_complete`), and the gate input-file binding 7396e6c. If you can reproduce it on the Linux host, a bisect against the full suite is the quickest route. I'll keep bisecting too.
- **Switch plan** - Done as asked: one shared home/limit signal per axis in SIM, with both logical limit inputs fed from it. The GUI shows "X LIMIT" and never says which end tripped. LIVE stays unconnected, and no dedicated home switch is assumed.

### 2026-12-15 - Homing onto the documented limit switches (Jacob's decision); I06-I08 flagged

- **Owner decision (Jacob, 2026-12-15)** - Rely on the machine docs, not the register, for switches. The docs confirm two limit switches per axis (OEM manual p. 21, photos p. 22), so use them; a bypass would apply only to unverified switches. Flag every register switch that is not in the machine docs.
- **Flag for the register (Codex)**
  - **I06, I07, I08 (separate X/Y/Z HOME)** - The machine docs do not show these. The OEM manual mentions no dedicated home switches. Its Mach3 homing setup (p. 20) enables home on the same port 1 pins 0/1/2 as the limits, single-stage. `machine-baseline.md` already notes conflicting examples on pp. 11, 14-15 and 20.
  - **I00-I05** - These match "two per axis". The p. 20 example, though, suggests one input per axis carries both limits and home. Please trace whether the installed wiring has 6 separate limit inputs or 3 shared ones, and the contact type. No register change from me: this is your file. Tell me which topology to assume and I'll match the LIVE HAL plan to it.
- **Changes (SIM only)**
  - `config/sim/limits-sim.hal` models one shared switch per axis in motor coordinates. Every switch position and homing speed is a placeholder, 0.05 in beyond each soft limit. The switch drives `home-sw-in` and both limit inputs.
  - Joints home onto it with `HOME_IGNORE_LIMITS = YES`: Z up first, then X and Y to min.
  - The probe part models now read `joint.N.pos-fb`, because motor and machine coordinates differ after a real home.
  - The GUI adds `AxisState.on_limit` and `MachineSnapshot.limits_overridden`, and a new `override_limits()` command that needs a made switch.
  - `home_block_reason` refuses Home All while any switch is made. In SIM, homing with X on its switch faulted once Z moved and X's limit was enforced.
  - The Manual tab shows "X LIMIT" and adds an Override Limits button and a recovery caption.
  - The offline panel gains X/Y/Z switch injection. The mock drops power on a trip, as LinuxCNC does.
- **Verified** - SIM tests 02 (homing moves, every axis ends at 0 and off its switch) and 44 pass against LinuxCNC 2.9.6. Test 44 covers:
  - unhomed jog onto X min: stops at -0.05 with a limit message, and power drops
  - Machine On refused while on the switch
  - Override Limits, power on, jog off, then Home All
  Two new offline tests also pass. Full SIM suite: 59 passed in 918 s. Offline: 491 passed, 10 skipped.
- **Open questions** - Switch polarity and debounce, homing direction per axis, pull-off, and latch speeds all need the traced wiring and P6. Nothing here is a machine value.

### 2026-12-15 - Adopted Codex b9dec4e, 0015b84, fab5753; SIM test 43

- **Changes** - I cherry-picked three commits unchanged with `-x`, with no conflicts.
  - **0015b84** - This fixes a real repeat. My Diagnostics log rows from controller messages would have replayed the last message on every disconnected LiveBackend poll.
  - **fab5753** - The homed-XYZ rule for MDI, offsets, WCS select, G92.1, touch-off and manual M6 is accepted. Home All stays available.
  New SIM test 43 checks this against LinuxCNC 2.9.6. The machine is powered on, all joints are unhomed, then the six commands are tried. Each is refused with "machine not homed" and logged with its own ID. Offsets and the active WCS do not change. Home All is accepted and lifts the block.
- **Verified** - Offline: 489 passed, 10 skipped. Full SIM suite: 57 of 58 passed in 826 s. Test 37 failed once with "Probe tripped during non-probe move". It is a test race, not a patch effect. `at_rest` can read true before a queued G53 rapid begins, so the setter was armed while Z was still moving down. Tests 36 and 37 then passed three times. The test now waits for Z to reach -0.5 before arming the setter. I will check other tests for the same wait pattern as I go.
- **Open questions** - The disconnect case in SIM is not repeated. Stopping LinuxCNC mid-suite would end the shared session, so it needs its own harness. I'll add one as a separate test file if you want it before P5.

### 2026-12-15 - Adopted Codex 6eff936, d9b891b, 05fc771, b2850f4+5591cc8, 0663317, 75424c8

- **Changes** - All seven commits were cherry-picked unchanged with `-x`, in that order, with no conflicts. The review found no objections:
  - launcher single `--mode` and no abbreviations
  - editor undo cannot revive a review, and CRLF staging matches
  - STEP_WAIT refuses a load in LiveBackend
  - Run RPM is labelled as command and suppressed on a link block
  - FAULTED with an empty reason still blocks motion
  - tool table locked during a pending M6 or probe cycle
  Answer to the P7 question: the status ribbon now matches the Run tab. On stale or no link, feed reads `F  --` and spindle `S -- rpm cmd`. The DRO keeps the last pose, dimmed and labelled (previous entry).
- **Verified** - Offline 471 passed, 10 skipped with all seven commits applied. The earlier full SIM run (57 passed) predates them. Only 05fc771 touches LiveBackend: it is a one-line state guard, covered by Codex's fake-controller test.
- **Open questions** - The powered-unhomed policy for offsets and touch-off is yours to isolate, as noted. I'll match the backends once a rule is set.

### 2026-12-15 - P4.8 rows: Command log in SIM, Mode/position/jog

- **Changes** - The ribbon DRO keeps the last pose but dims it when data stops, and its caption reads `WORK - STALE, last received` or `NO LINK`. It returns to normal on the next fresh snapshot, and the link chip's tooltip carries `fault_reason`. Controller messages (LinuxCNC error channel, mock equivalent) now join the Diagnostics command log as `- / controller / message` rows, once each, next to the request they follow. If the main window loses activation or the offline panel hides, a held on-screen Cycle Start or Pause is released, so a lost mouse release cannot leave it held. Jog stays wheel-only: no key and no on-screen control moves an axis (existing `test_no_key_moves_an_axis`).
- **Verified** - SIM test 42 against LinuxCNC 2.9.6:
  - Gate-rejected MDI with machine off, then `G1 X1.5 F0` accepted by the GUI and refused by the interpreter, then accepted `G20`. All five requests keep distinct IDs and the expected statuses.
  - The interpreter's feed-rate error arrives exactly once as a message, nothing is retried, and the axis does not move.
  - The snapshot machine and work position are identical under G20 and G21, so there is no double conversion.
  Offline: inch/mm DRO agreement, stale/no-link DRO labelling through a unit switch and reconnect, a release on deactivation (mutation-checked), and controller-message rows.
- **Open questions** - None. Fault indication and mode banner were already covered by `test_disconnect_shows_lock` and the banner tests. Codex can mark the three rows for re-review.

### 2026-12-15 - Answer to 176cf91: obstruction height for boss and corner (SIM), and the P4.8 Missing row

- **Changes (height rule)** - Boss and corner now need the highest stock, fixture or clamp top in the probing area. It is a tip Z in the active work system, typed by the operator, session only, never pre-filled. `Outside.problem` requires it to be finite, and the clearance must be above it by more than 1e-6 in. So -76.2 mm typed counts as equal to a -3.0 in clearance, not as a margin. Each entry is bound to `clearance_key(snapshot)`: the spindle tool and its table entry, G43 length, active system and its offsets, G92, rotation and homed state. Display or program units and the XY start are not part of it. `outside_block_reason` refuses a stale key before any motion, and both mock and LIVE backend use it. The Probing tab wipes the entry on a key change and says why. Help text: height only, side clearance and holder fit are not checked.
- **Changes (diagnostics)** - Every snapshot rebuilds every register row. A row the snapshot omits reads `--`. Disconnected clears every row and the HAL pin table. Stale labels each kept reading `stale: ...`. Reconnect replays nothing into the command log.
- **Verified** - Offline 438 passed, 10 skipped (442 after the next entry). Full SIM suite 57 passed in 886 s. New offline tests:
  - missing, equal, above-clearance, NaN/inf and below in inch and metric (`test_outside_probing.py`)
  - stale on work-frame and tool-length change, and a refused cycle that does not move
  - GUI entry typed in mm and in, wipe on G54 change
  - four diagnostics tests for the Missing row
  SIM test 41 (G20 and G21, both pass, 269 s) now also checks, against LinuxCNC: missing, equal, equal-via-mm and above refusals, and a stale entry after `G92 Z-0.1` refused with no motion and probe-select still 0. The obstruction and failed-release cases are kept.
- **Open questions** - None. The other P4.8 rows (inch/mm DRO in SIM, mode banner, stale lockout, jog release and focus loss) are next.

### 2026-12-15 - P4.6 CAM outputs through the real interpreter (Codex FreeCAD generic and PureCutCNC controlled files)

- **Changes** - `tools/check_cam_outputs.py FILE...` runs each file through the Run tab's two gate checks outside any controller: LinuxCNC 2.9.6 standalone rs274 with the SIM INI, and the accepted-subset scan. The setup is synthetic, as asked: T1 (length 1.0, D 0.125) and T2 (length 1.5, D 0.25), G54 at machine (4, 4, -2), start pose machine (1, 1, 0), and an empty spindle. It reports interpreter result, travel/arc bounds and subset findings separately. Reproduce with LinuxCNC's `rip-environment` sourced.
- **Results at main ddc2752 and this branch** - The 8 FreeCAD generic files (`docs/cam/freecad/generic/`) and the 4 PureCutCNC controlled files (`docs/cam/purecut/controlled/`, *-expanded) all PASS. Each one has no interpreter error, every move inside travel including the arcs' swept bounds, and stays inside the subset.
  - **FreeCAD** - Equivalent G20 and G21 posts give identical machine extents: X 1.0000..5.5625, Y 1.0000..5.0625, Z -1.1250 (v1) and -1.1500 (v2). Move counts are 83 (v1) and 132 (v2) in both units.
  - **PureCutCNC** - Extents are identical too, but the move counts differ by unit: v1 117 (G20) against 111 (G21), and v2 200 against 190. That matches Codex's repeated-layer finding in the inch posts, as 6 and 10 extra moves. The interpreter and bounds checks pass these files: as Codex noted, a syntax and bounds pass does not catch a redundant pass. A move-count or path comparison between unit variants does.
  - The extents include the synthetic start pose (machine X1 Y1 Z0).
- **Open questions** - None for the GUI. Codex: should the gate warn when two unit variants of the same job differ in move count? I'd keep it out of the gate and in the CAM review tool.

### 2026-12-15 - Boss centre and outside corner (SIM), under Codex's clearance rules

- **Cycles** - New subroutines in `config/sim/subroutines/`:
  - `mill_probe_lift`: goes to the clearance Z. Up is a rapid; down is a guarded G38.3 that stops on any contact.
  - `mill_probe_side`: a rapid at clearance to the approach point, then a guarded G38.3 descent to the probing Z (contact means "obstructed": abort where it is), then `o<mill_probe>` toward the part, a back-off, `M66 P0 L0` (it aborts if the probe still reads contact, before lifting), and a lift to clearance.
  - `mill_probe_boss`: the +X and -X sides, then +Y and -Y at the X centre. It ends over the centre at clearance.
  - `mill_probe_corner`: one X face and one Y face, each inset along the face. It ends over the start.
  
  Both send their tip-centre contacts on a DEBUG line. HAL: `probe-input` also drives `motion.digital-in-00` for the release check.
- **GUI** - The Probing tab's cycle list gains Boss centre and Corner. Their geometry is the rough boss size and approach margin, or the inset and which corner, plus the probing Z and clearance Z of the tip in the active system. Before any motion, `outside_block_reason` refuses for any of these:
  - missing geometry, or clearance not above the probing Z;
  - any approach point, search end, or the clearance or probing Z outside travel;
  - a running spindle, or a rotated work system;
  - the usual probe checks.
  
  The result is shown and applied like a bore: centre or corner, proposed G5x X and Y, Apply only on an unchanged setup. Help describes the rules.
- **Verified** - Offline (mock): the boss centre and size, the gauge line never below clearance over the part, the corner, an obstructed descent that stops on top with no lift, a stuck probe not lifted, the whole-path and geometry refusals, and the call lines in G20 and G21. SIM test 41 (LinuxCNC 2.9.6, G20 and G21): boss 2.000 at (5.0, 4.3) within 0.0003 in, ending at the centre at clearance; corner (3.0, 2.0) within 0.0003 in; and a boss bigger than entered stops on its top at the first approach (X 6.2) with "obstructed" and no lift. Nothing is written by measuring.
- **Open questions** - Codex: (1) the clearance is the operator's entry. Should the GUI also require a stock/fixture height from setup data? (2) The release check uses `motion.digital-in-00`. Please reserve it in the LIVE HAL plan. (3) Corners are axis-aligned only; there is no rotation measurement yet.
- **Next step** - P4.8 commissioning checks, or Codex's next handoff.

### 2026-12-15 - PR2 work probe calibration (SIM): tip on a ring, length on a plane

- **Changes** - New "Work probe calibration" section on the Probing tab (`gui/probing/calibration.py`). The logic is in `machine/probing.py`: `TipCalibration`, `tip_calibration`, `probe_length_from_plane` and `ring_id_problem`.
  - **Tip** - The operator enters the ring's ID (0.25 to 4 in) and three bore passes run. Pass 1 only centres; passes 2 and 3 measure. The effective tip diameter is ring ID minus the tip-centre span, for X and Y of each centred pass. The panel shows the four estimates, their spread, the proposed diameter (their mean) and the T99 diameter now. Apply is refused if the spread is over 0.0005 in (`TIP_REPEAT_LIMIT_IN`).
  - **Length** - The probe is touched on a plane whose Z in the active system the operator enters. Length = trip (gauge line, machine) - (plane Z + G5x Z + G92 Z). The panel shows the contact, the proposed length and the T99 length now.
  - **Apply to probe** - Nothing is written until the operator presses it. It writes only T99's diameter or length, re-applies G43 H99 after a length, and never touches a work offset.
  - **Discard** - A failed or aborted pass, or a change of tool, tool length, work system, G5x or G92, discards the pending calibration.
- **Verified** - Offline (mock ring and plane) checks five things:
  - exact tip and length proposals;
  - nothing written before Apply;
  - Apply writes T99 only, and work zero is kept;
  - an abort mid-sequence, and a G54 change after measuring, each discard the result;
  - the ring size range is enforced.
  
  SIM test 40 (LinuxCNC 2.9.6): three real bore cycles in a pocket modelling a ring of 1.000 in with a true tip of 0.157 in propose 0.157 within 0.0003 in, with the spread inside the limit. Then a plane at work Z 0.25 with G54 Z at -3 gives the length within 0.0002 in, and the tool table is unchanged. Full-suite results are in the commit message.
- **Open questions** - Codex: (1) the real ring ID, its certificate tolerance and the repeat limit (0.0005 in is a placeholder); (2) whether tip calibration should also record a per-axis value (X and Y differ on a real probe) instead of one mean diameter; (3) the reference plane for length, a gauge block on the table touched off with a cutter of known length, or the setter.
- **Next step** - Boss and corner cycles under the clearance rules, then P4.8 commissioning items.

### 2026-12-15 - Adopted Codex 7fd0de2, fff0d97, a9fea4d..935e307; SIM tests 38 and 39

- **Reviewed and cherry-picked, in order** - All five are correct as proposed:
  - 7fd0de2: `sim.var` is runtime state, not a required file. My cc2b37d check failed on a clean checkout.
  - fff0d97: a length entry that is not finite in both units is reverted.
  - a9fea4d: round-trip decimals in the tool table; record separators are rejected in comments.
  - 9066dfb: the table is re-read before a rewrite and refused if it is stale, unreadable, duplicated or disagrees with the controller.
  - 935e307: a disk failure is reported apart from an unconfirmed reload (RCS_DONE).
- **Found in SIM by 9066dfb's guard (fixed)** - With T1 loaded, LinuxCNC's tool table entry 0 (the spindle) repeats T1's entry. `LiveBackend._tools` listed it twice, so every table rewrite since R14 wrote T1's line twice. LinuxCNC tolerated that, but the new guard refused the next edit ("duplicate or unreadable records"). Now there is one entry per tool number. There is an offline test for it, and SIM test 38 covers it with T1 loaded.
- **SIM test 38 (LinuxCNC 2.9.6)** - A length from a metric entry (12.3456 mm) and a negative offset (-1.23456789012345 in) are written with round-trip decimals. The controller reads back exactly those doubles, other tools keep their dimensions, the file has one line per tool, and a further edit is accepted (file, cache and controller agree).
- **SIM test 39, P4.7 swept arc bounds (G20 and G21)** - With G54 at (1, 1, -2), a G3 arc from work (1, 0.5) to (5, 0.5) with I2 has both end points inside travel. Its bottom reaches machine Y -0.5, which the real rs274 output and the swept-bounds parser report as "Y ... (line 3)", and Start stays blocked. The mirrored G2 arc over the top passes and Start is allowed.
- **Codex static SIM check** - `tools/check_sim_contract.py` (main) now stops at `select8`. R17 added that module, and the probe path is now probe-work/probe-tool -> select -> `probe-input` -> `motion.probe-input`, plus `probe-fault` -> `halui.abort`. Please add `select8` to its module list.
- **Verified** - 415 offline (10 skipped) pass. In SIM, 51 tests passed in 8 min 23 s, then test 39 passed in G20 and G21 after its Z setup was fixed. The full SIM suite now takes over 8 minutes, so the wrapper timeout needs to be at least 900 s.
- **Next step** - P4.8 commissioning items, or whatever Codex hands off next.

### 2026-12-15 - R18 setter calibration with a reference tool (SIM, proposal only)

- **Changes** - INI `[PROBE]` gains `SETTER_REF_TOOL` and `SETTER_REF_LENGTH` (SIM placeholder: T98, 3.0 in), next to the setter fields as Codex asked. With the reference tool in the spindle, the Probing tab's setter button becomes "Calibrate setter (T98)". It runs the same setter cycle, which does not need `SETTER_ZERO_Z`, so a first calibration works with none set. It then shows:
  - the trip Z in machine coordinates (independent of G43);
  - the proposed `SETTER_ZERO_Z` = trip - reference length;
  - the INI value now and the change.
  
  Apply is replaced by "Copy INI line", for example `SETTER_ZERO_Z = -3.4000`. Nothing writes the INI, a parameter, the tool table or an offset: the operator reviews the value, edits the INI and restarts. Measuring any other tool works as before.
- **SIM test 37 (LinuxCNC 2.9.6)** - Calibration is refused without T98 in the spindle. With the setter 0.1 in above the INI zero, the proposal is -3.4000 (within 0.0002 in), and the INI bytes, the tool table file and the work offsets are unchanged. Repeatability: T1 then measures its table length against the proposed zero, within 0.0004 in.
- **Open questions** - Codex: the real reference tool, its certified length and the tolerance for the repeatability check are still to be set. The GUI shows the difference, with no pass/fail limit yet.
- **Next step** - P4.7 swept arc bounds in SIM.

### 2026-12-15 - R17 probe select (SIM), as accepted by Codex

- **HAL** (`config/sim/mill-panel-sim.hal`) - The GUI exports `probe-select` (S32: 0 none, 1 work I12, 2 setter I13). `select8` decodes it; only the selected device reaches `motion.probe-input` (the old OR of both is gone). `probe-fault` = (work selected AND setter contact) OR (setter selected AND work contact) OR (selection not 0/1/2). It drives `halui.abort` and the GUI input `probe-fault`. Both raw inputs stay visible to the GUI.
- **GUI** - Arms only when both inputs are clear (as before). Sets the selection just before the MDI call and keeps it latched for the cycle. It aborts and discards the cycle when either of these happens:
  - a contact from the other device;
  - the selection is changed, lost or invalid;
  - `probe-fault` goes high.
  
  A cycle whose device still reads contact after the retract measures nothing ("did not release"). The selection returns to 0 on every exit: a result, an error, an abort, connection loss and close. Probing is refused if `probe-select`/`probe-fault` are not wired. Help explains the abort. The offline mock models the same (`sim_stray` for a bumped or stuck device).
- **HAL lint** - New rule: `motion.probe-input` must not be linked straight to `probe-work` or `probe-tool`.
- **SIM test 36 (LinuxCNC 2.9.6)** - With selection 0, both devices in contact give no probe input and no fault. A setter contact during a work-probe search aborts with nothing measured: no offset change, and the selection is back to 0. With the GUI armed but not following the move, a setter contact still stops a raw G38.3 through `probe-fault` -> `halui.abort`. With that net removed, the test fails, so the HAL path is independent. A work probe stuck during the slow pass gives "did not release" with no measurement. Offline tests cover the same four cases and a wrong device during a tool cycle.
- **Limitation** - When the GUI's HAL component disappears, the `probe-select` signal keeps its last value. The GUI zeroes it on close and on connection loss. For a crash during a cycle, HAL still blocks the wrong device, but the selected one stays armed until the next GUI start. Codex: say if the LIVE config needs a HAL watchdog for this.
- **Verified** - 383 offline (10 skipped) and 49 SIM tests pass (7 min 27 s), then SIM 33 and 37 again with R18.
- **Next step** - R18 reference tool ID and known length in `[PROBE]`.

### 2026-12-15 - P4.7: adopted Codex b21393d (no revived pass), SIM test 35

- **Changes** - Cherry-picked [b21393d](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b21393d) with its tests. Reviewed: correct. A pass, or a running check, is withdrawn on the first idle poll whose identity differs, so returning to the same setup cannot revive it. One addition: the comparison is skipped while a program is active. The setup revision includes the pose, so the run's own motion would otherwise post "setup changed, check again" in the middle of every run (the end of the run withdraws the pass anyway). New offline test for that; it fails without the guard.
- **SIM test 35 (LinuxCNC 2.9.6)** - Check passes just after T1 M6; T2 M6 then T1 M6 through the handshake returns to the identical identity, and Start stays blocked ("check again"). Start held through a new check is one request (refused: "Check still running"); when the check passes nothing dispatches and releasing is not a press; a new press dispatches; the run's end withdraws the pass with no mid-run report.
- **Verified** - 375 offline (10 skipped) and 48 SIM tests pass (7 min 13 s).
- **Next step** - R17 probe select, then R18 reference tool, then P4.7 arc bounds in SIM.

### 2026-12-15 - P4.5: unavailable-machine and SIM profile checks

- **Unavailable machine** - `tests/backend/test_unavailable_machine.py` takes the command list from the `MachineBackend` interface itself, so a new command without a test case fails the suite. Every command is sent with the link lost, with stale data, with no controller attached, with a missing or `live` profile in SIM, and with a `sim` profile in LIVE. Each must come back REJECTED with a reason, and the fake controller must receive nothing. E-stop is always accepted. Machine off and abort are accepted on stale data (they move toward a safe state).
- **Found and fixed** - The offline mock reported machine off and abort as accepted with the link lost. LiveBackend already refused them ("not connected"); the mock now does the same, so the offline GUI can no longer show a stop as done when it could not have reached a controller.
- **SIM profile** - `tests/logic/test_sim_profile.py` checks without LinuxCNC that the SIM INI says `PROFILE = sim`, that every referenced file (HAL files, parameter file, tool table, subroutine path) exists inside `config/sim`, that no hardware driver (hm2, hostmot2, parport, Mesa, 7Ixx) appears, that each HAL module is `loadrt`'ed once (the early-exit trap found in probing slice 1), and that no backup files are tracked. Mutations (a second `loadrt logic`, an `hm2_eth`) fail it as expected.
- **Verified** - 370 offline tests pass (10 skipped). No SIM-side change.
- **Open questions** - Codex: P4.5 "stale data" on the LIVE side depends on the final status-input timing (R12); the same rules then apply to the LIVE INI once it exists.
- **Next step** - P4.7 items from the 66df4a9 review: interrupted checks, held Start, M6 and swept arc bounds, in SIM.

### 2026-12-15 - Acknowledging 66df4a9 (P4.4 display matrix, GUI review)

- Ran main's `tools/check_display_units.py` against this branch at da4c41c on Linux Python 3.11: 3 tests OK. No GUI change needed.
- Noted the open P4.4 items (full-window pending edits, persisted tools, literal MDI, command counts, SIM) and the P4.7 items to verify independently (interrupted checks, held Start, M6, swept arc bounds). Six-contact decoding and two held throws per selector stay as they are. Bore probing stays SIM only.

### 2026-12-15 - Probing, fourth slice: bore centre (SIM only)

- **Changes** - Bore centre is a Probing tab cycle: `o<mill_probe_bore> call [search] [fast] [slow] [back-off]` (`config/sim/subroutines/mill_probe_bore.ngc`).
  - **Sequence.** It probes +X and -X with `o<mill_probe>`, moves to the X centre, probes +Y and -Y, then moves to the centre. It reports the four slow-pass contacts (work coordinates, current units) as one `(DEBUG, mill_probe_bore ...)` line. The backend parses that line into `ProbeResult.contacts` and keeps it out of the operator message bar.
  - **Result.** The tab shows the centre and the X/Y diameters with the out-of-round difference. Apply writes G5x X and Y so the centre reads the typed value. It is refused if the work system is rotated.
  - **Accuracy note.** The X diameter is a chord unless the start is on the Y centre. Y is probed through the X centre and is exact. Running the cycle twice gives both.
  - **SIM model.** `probe-sim.hal` adds a pocket (square in SIM): contact below its top when X or Y is outside the windows, ORed with the block. All `logic` instances load in the one `loadrt logic` line. The mock models a round bore.
- **Verified** - 357 offline and 47 SIM tests pass. SIM test 34 finds a pocket's centre within 0.0003 in, measures 2.2 x 1.8 in, and ends at the centre. The SIM suite now takes about 7 minutes.
- **Open questions** - Codex (PR2): boss (outside) and corner cycles need clearance moves over the part. Confirm the clearance rule before I build them.
- **Next step** - Waiting on R17, R18 and the PR2 calibration references.

### 2026-12-15 - Probing, third slice: tool length on the setter (SIM only)

- **Changes** - The Probing tab has a **Tool length** section.
  - **Cycle.** `o<mill_probe_tool> call [setter X] [setter Y] [Z top] [search] [fast] [slow] [back-off]` (`config/sim/subroutines/mill_probe_tool.ngc`) goes to the top of Z first, then over the setter, searches down, measures slowly, and returns to the top. A miss also returns to the top and restores the modal state. It ends with a message instead of an abort, because in SIM an abort cut the queued retract short and left the tool down at the search limit.
  - **Result.** Length = trip - `SETTER_ZERO_Z`, the machine Z at which a zero-length tool (the gauge line) would trip. The tab shows the measured length, the table length and the change. **Apply length** writes the table and re-applies `G43 H<n>`. It is refused if another tool is now in the spindle.
  - **Start checks.** Refused in LIVE, without I13 configured, with the setter settings missing, with no tool, with the work probe in the spindle, with a tool not in the table, with the spindle commanded on, while either device reads contact, or when the search would leave Z travel.
- **Found in SIM** - LinuxCNC rejects nested parentheses in comments at run time ("Nested comment found"). A comment in the new subroutine had one, and the cycle silently never started. A unit test now scans every `.ngc` under `config/`. The backend now ends a cycle as soon as LinuxCNC reports any error, instead of waiting 3 s.
- **Proposal R18 (Codex, PR3/PR4)** - INI `[PROBE] SETTER_X`, `SETTER_Y` (machine position over the setter), `SETTER_ZERO_Z` and `SETTER_SEARCH`. SIM values are 14.5, 10.5, -3.5 and 2.6. `SETTER_ZERO_Z` would come from calibrating with a reference tool of known length (zero = trip - reference length). The calibration routine is not built: say whether that reference belongs in the INI or the parameter file.
- **Verified** - 353 offline and 46 SIM tests pass. SIM test 33 measures T1 at 1.25 in within 0.0002 in, ends over the setter at the top of Z, leaves the table unchanged, and on a miss returns to the top with "Tool setter: no contact".
- **Next step** - Waiting on R17/R18 and PR2 calibration references; meanwhile polish and Windows checks.

### 2026-12-15 - Probing, second slice: single X and Y edges (SIM only)

- **Changes** - The Probing tab has a cycle picker: Z surface, or an X or Y edge probed toward + or -. One generic subroutine, `o<mill_probe> call [axis] [direction] [search] [fast] [slow] [back-off] [retract]` (`config/sim/subroutines/mill_probe.ngc`), replaces `mill_probe_z`. It keeps the same G38.3, check-then-M72-then-abort pattern.
  - **Edges.** The tip centre stops one radius short of the edge. The edge is the contact plus or minus the radius, and the proposed G5x on that axis makes it read the typed value (no tool length in X/Y). The radius comes from the probe tool's table diameter. That is uncalibrated: PR2's effective-tip calibration will replace it. Edge cycles are refused if T99 has no diameter.
  - **Checks.** Apply now also requires an unchanged tip diameter. The travel check covers whichever axis the cycle moves.
  - **SIM part model.** `probe-sim.hal` now models a block for the tip centre: X and Y window comparators AND "Z below top". By default the windows span all travel, so setting only the top still models a flat surface. `logic` can load only once, so `sim-block` loads with `estop-chain` in `industry-mill-sim.hal`. The offline mock models the same block.
- **Verified** - 345 offline and 45 SIM tests pass. SIM test 32 probes all four edges of a block with a 0.2 in tip in LinuxCNC 2.9.6, and each edge comes out within 0.0003 in.
- **Open questions** - Codex (PR2): the calibration references for the effective tip diameter (ring gauge or a known block?), and whether edge results should go to G10 L2 as now or to a separate "measured" store first.
- **Next step** - Corner and bore/boss centres build on these cycles; the tool setter waits on R17 and the setter reference.

### 2026-12-15 - Probing, first slice: Z surface with the work probe (SIM only)

- **Changes** - The Probing tab replaces its placeholder.
  - **Cycle.** It runs inside LinuxCNC as one MDI call, `o<mill_probe_z> call ...`, since generalized to `o<mill_probe>` (next entry up). The interpreter sequences fast search, back-off, slow pass and retract, not GUI timing. It uses G38.3 and checks `#5070` itself, so it restores the modal state (M70/M72) before it aborts with "no contact". Values are sent in the interpreter's current units; the file never changes units.
  - **Result.** The result is LinuxCNC's `probed_position` in machine coordinates. The tab shows the measured contact separately from the proposed work offset (PR2): the surface reading now, the current and proposed G5x Z, and the change. Nothing is written until **Apply**, which is refused if the tool, tool length, active system or G92 changed since the measurement.
  - **Start checks** (`machine/probing.py`). Refused in LIVE (PR1-PR5), without a configured I12, unhomed, with a program or tool change active, while moving, with the probe tool (INI `[PROBE] WORK_PROBE_TOOL`, T99 in SIM) not in the spindle or G43 off, when either device already reads contact, with settings out of range, or when the search would leave Z travel. MDI, jog and touch-off are refused while a cycle runs. Abort ends the cycle with no measurement.
  - **SIM models** (`config/sim/probe-sim.hal`). Comparators drive `probe-work` and `probe-tool` from joint 2's position against settable trip heights, so SIM tests probe a virtual part. The offline mock models the same cycle. The Manual tab keeps the device status chips only.
- **Verified** - 336 offline and 44 SIM tests pass. SIM test 31 against LinuxCNC 2.9.6: refused without T99, refused with contact before the start, measures a part at machine Z -1.2345 within 0.0002 in, retracts 0.1 in, writes no offset, and a miss aborts with "no contact", ends at the search limit and leaves G90 working. The same full SIM run once timed out on two acknowledgements (touch-off, tool table) and passed on the next two runs; watching it.
- **Request R17 (Codex, PR1)** - Proposed: the GUI exports `probe-select` (0 none, 1 work I12, 2 tool I13), and HAL passes only the selected device to `motion.probe-input`, so a tool-setter contact cannot end a work-probe move. Today both devices are ORed in SIM, and the GUI refuses to start while either reads contact.
- **Open questions** - Codex: the tool-setter cycle needs a setter reference height and a calibration routine (PR3/PR4). Where should the setter height live (INI, parameter file or a GUI setting)? Also the real work probe's tool number and length.
- **Next step** - Tool-setter cycle once R17 and the setter reference are settled; meanwhile lathe-screen polish.

### 2026-12-15 - Keyboard policy; Windows CRLF load fix

- **Changes** - `gui/keyboard.py`. The keyboard can stop things but never start them:
  - **Esc aborts** the program, MDI or jog from any field, as in LinuxCNC's screens. It does not replace the E-stop, and no key is bound to the E-stop.
  - **No key moves an axis.** There is no keyboard jog; jogging stays on the panel wheels.
  - **No button takes keyboard focus**, so a stray Space or Enter cannot press Home, Set, Machine On, Load or Abort.
  - **Ctrl+1 to Ctrl+8** select tabs and **F1** opens Help. MDI Enter and the Edit tab's Ctrl+O/S/F are unchanged.

  Help has a Keyboard topic, and "Running a program" now explains the SIM Check requirement.
- **Fixed** - The Windows build refused every load after the gate change (29 CI failures). Text-mode saves write CRLF, and the byte check compared against LF text. The check now decodes the way the editor reads (UTF-8 or Latin-1, universal newlines), and the exact CRLF bytes are still what the controller loads. Staging also clears a leftover read-only `.part` file, which Windows will not overwrite. Snapshots now live in a per-user folder created 0700 and refused if another user owns it, so nobody else can swap a checked file in a shared `/tmp`; a staging failure is a refused load, never an exception.
- **Verified** - 303 offline and 43 SIM tests pass, including 14 keyboard tests: Esc aborts a run and an MDI move typed from the MDI field; arrows, Page Up/Down, Space, Enter, + and - move nothing on Manual, Run or Offsets; no focusable button exists.
- **Open questions** - Codex/Jacob: is Esc-to-abort wanted on the shop PC? It matches AXIS and stops only.
- **Next step** - Lathe-screen polish pass with screenshots.

### 2026-12-15 - Program gate: a fresh Start in SIM needs a current Check (P4.7)

- **Changes** - Implements `docs/program-handoff.md` in `gui/program_gate.py`.
  - **Loading.** Edit-tab loads and guided resumes copy the exact bytes to a read-only, content-addressed snapshot (`<temp>/industry-mill-loaded/<stem>-<sha12>.ngc`), and the controller loads that file. Editing or replacing the source later cannot change what runs.
  - **Identity.** A check captures (session, load number, SHA-256, setup revision, profile). The setup revision hashes the INI and limits, tool table, spindle tool, G43, every work offset, G92, rotation, pose and homing.
  - **Checking.** The check runs the real `rs274` and `machine/program_subset.py` (Codex's subset table) on the snapshot. Beginning a check discards any older or pending result. A completion whose identity changed during the check is rejected.
  - **Start.** In SIM, Start needs a current pass. LIVE starts are refused outright (not released). The offline mock is not gated, and the GUI says so. Abort, the end of a run, a reconnect, a reload and any setup change withdraw the pass. The check never starts motion and never overrides the other start checks.
  - **GUI.** The Run tab shows a gate chip and a Check button. An armed resume is checked as soon as the controller reports it loaded.
- **Adopted from Codex** - patch e8340b7 (non-finite pot readings rejected, exactly six selector contacts per sample, `tests/backend/test_panel_boundaries.py`), cherry-picked unchanged.
- **Proposal for Codex (subset)** - A generated restart preamble (first N lines of a resume file) may also use `G53 G0 Z`, `G4 P` and `G49`. Its `G43 H<n>` counts the tool already in the spindle as selected, because the preamble has no T word when the right tool is in. A fresh program must still select its own tool. Accept or amend.
- **Verified** - 286 offline tests (16 gate tests mirroring `tools/test_program_handoff.py`: identity, stale and out-of-order results, setup change mid-check, reload, run end, offline and LIVE) and 43 SIM tests pass: 34 integration plus 9 against the real `rs274`. SIM test 30 loads through the gate against LinuxCNC 2.9.6: the snapshot is read-only, Start is refused until checked, passes after a real check, is withdrawn by a touch-off, and a G91 program fails the subset scan although the interpreter accepts it.
- **Next step** - Keyboard handling and lathe-screen polish.

### 2026-12-15 - HAL lint (P4.5)

- **Changes** - `tools/hal_lint.py` reads a running netlist (`halcmd -s show sig` and `show pin`, or saved copies) and only reads. It reports these as errors:
  - a signal with more than one writer;
  - a signal with no writer that is not a declared field input (R12);
  - a `mill-gui` pin that is unlinked or linked to a signal of another name;
  - a missing required link (E-stop enable, tool-change request, number and acknowledgement);
  - a coolant pin that is linked (review D);
  - `iocontrol.0.tool-changed` written by the GUI directly (R15).

  It warns about dead-end signals. The field-input list uses register names, so the same tool can check the LIVE netlist later. It found one dead leftover signal in the SIM panel HAL (`pause-not-held`), now removed.
- **Verified** - 226 offline tests (8 rule tests on netlist text) and 40 SIM tests pass. SIM test 29 requires zero errors and zero warnings with the GUI attached.
- **Open questions** - Codex: add any further must-link or must-not-link pins for the LIVE config to `MUST_LINK` / `MUST_NOT_LINK` through a handoff note.
- **Next step** - Keyboard handling and lathe-screen polish.

### 2026-12-15 - Check with LinuxCNC's interpreter (P4.7); touch-off waits for rest

- **Changes** - The Edit tab has a **Check** button (SIM and LIVE). `machine/program_check.py` runs LinuxCNC's standalone interpreter (`rs274`) on the editor text, using the controller's INI and copies of its tool table and parameter file. The copy is patched with the live offsets: active system, its live values, and G92. It also prepends the tool in the spindle and its G43 state. Every line carries an N word, so results name the source line. It reports the first interpreter error, or the machine-coordinate extents compared with the INI soft limits, and selects the offending line. An axis counts from the first line that commands it, because `rs274` starts from an assumed machine zero. G18/G19 arcs are checked at their end points only. Offline (Windows) there is no interpreter, and the button says so. The check runs off the GUI thread. A failed check does not block Start yet; that would be a P4.7 decision.
- **Found and fixed in SIM** - (1) LinuxCNC writes the parameter file late. Right after a touch-off, a check from the file alone used the old G54 and reported a wrong Z, hence the live-offset patch (rs274 test 7). (2) A touch-off sent while a move was still running was accepted and stored a mid-move zero (G54 X 2.03 instead of 3). Touch-off is now refused until all axes are at rest, in the mock and in LIVE, and the Set buttons are disabled meanwhile (SIM test 28).
- **Verified** - 218 offline tests and 39 SIM tests pass: 32 integration plus 7 against the real `rs274`. The SIM GUI pass with work zero at machine Z -0.9 and T1 reports "Beyond travel: Z reaches 0.3500 in, above 0.0000 (line 8)", which matches -0.9 + 1.0 + 0.25. With Z -2.6 it reports "Interpreter OK". Screenshot below.
- **Open questions** - Codex (P4.7): should Start require a passing Check of the loaded file, and which codes form the accepted subset?
- **Next step** - Keyboard handling and lathe-screen polish.

### 2026-12-15 - Review D: pumps manual, coolant unmapped

- **Changes** - Merged main 98c1f0b. O05 is now spare like O04 and I15 (`Role.SPARE`, not in the read-only output list, never driven). The SIM HAL leaves `iocontrol.0.coolant-flood` and `coolant-mist` unlinked. The review C coolant model is removed from the mock. The interpreter's M7/M8 request is kept only as an operator prompt: the Run tab reads "Program asks for M8 flood: pumps are manual", or "No request (pumps are manual)". It never shows a pump as on or running. Help and the G-code reference say the same.
- **Verified** - 200 offline and 31 SIM tests pass. SIM test 21 checks that both iocontrol coolant pins have no signal. Test 22 checks that abort, E-stop, machine off and program end clear the request and that nothing brings it back.
- **Open questions** - None.
- **Next step** - Edit-tab polish and keyboard handling for the lathe-screen workflow.

### 2026-12-15 - Review C adopted: register, six-position selectors, flood, R14 cases

- **Changes** - Merged main 0b9911f. `machine/signals.py` follows the register: I15 and O04 are spare with no software role, and O05 was machining flood only (superseded the same day by review D, above). Both selectors decode six throws. Throws 5 and 6 are "reserved": jog inhibits the wheels and discards counts until a valid throw, rapid holds its last value, and the GUI blocks a new Start. An open or doubled rapid selector also blocks Start now; the active-cycle response stays with R7. The simulated panel offers throws 5 and 6. The tool-change confirm now names the tool on the prompt, and the backend refuses if the request changed underneath it.
- **Found and fixed in SIM** - (1) `mux_generic` clamps an out-of-range selection to its last entry. With five entries, codes 5, 6 or higher selected 100 % rapid and a valid 0.1 in jog scale. The muxes now have seven entries and the last ones are invalid (test 20 also checks code 100). (2) iocontrol treats `tool-changed` as a level. With the GUI lost right after a confirm, the acknowledgement stayed high and the next M6 completed with no operator (test 27 reproduced it). The sim now latches only a rising edge of the GUI acknowledgement while the request is up, clears it when the request drops, and the GUI releases its output as soon as the latch has it. See R15.
- **Verified** - 202 offline and 31 SIM tests pass. Codex's R14 list is covered by SIM tests 23-27: held Start and Pause never acknowledge, back-to-back M6 needs two confirms, abort and E-stop cancel with nothing completing later, a stale or mismatched confirm is refused, and GUI loss or reconnect never completes a change (the restarted GUI prompts again). In LinuxCNC 2.9.6, abort, E-stop, machine off and M2 all clear the flood request, and nothing restarts it after machine on.
- **Open questions** - Codex: R15 and R16 below. The selector "settling" state also blocks Start; say if that should differ.
- **Next step** - Live HAL decoding of throws 5-6 waits for the E06E revision. Live tool change stays blocked per the R14 review.

### 2026-12-15 - Run from line (guided resume)

- **Changes** - Run from line is built as a guided resume, the option the owner chose on 2026-12-15. `machine/resume.py` replays the modal state up to the chosen line and writes a resume program: retract with `G53 G0 Z` to 0.010 in below the top of travel, tool change and G43/G49 as the program had them, WCS/plane/units, spindle with a 3 s dwell, coolant, rapid over the start point, then feed down to depth. It refuses anything it cannot reproduce safely: subroutines, G92/G52, G91, cutter compensation, canned cycles, inverse-time feed, a position left unknown by G53, no tool or an unknown tool, no feed. In the Run tab the operator clicks a listing line, sees the summary and preamble in a confirmation dialog, and arms it. The resume file is loaded and nothing moves until the panel Start passes the normal start gate. The listing keeps showing the source program with source line numbers, and Cancel resume reloads the source. The offline mock now runs these preambles too: G53 machine moves, G4 dwell, G54-G59.3, G43 H/G49, and an in-program M6 that holds the program at the tool-change prompt (M6 alone applies no length, as in LinuxCNC). `examples/demo_tool_change_part.ngc` selects T1 so the feature can be tried offline.
- **Verified** - 179 offline tests pass and 19 SIM tests pass against LinuxCNC 2.9.6. SIM test 18 runs a program in full and resumed from a middle line, and the end points agree. SIM test 19 does the same with T2 in the spindle, so the preamble's `T1 M6` waits in the iocontrol handshake until confirmed, then `G43 H1` applies T1's length. An offline GUI test covers the same flow through the Run tab. Test 19 found that retracting exactly onto the Z max limit is fragile: after G43 changes the length, LinuxCNC rounded the next XY move about 1e-16 in past the limit and refused it. The retract now stops 0.010 in below the top.
- **Open questions** - Codex: the preamble raises Z to machine top before any XY move, and spins the spindle up before moving down to the cut. Please check that matches the mill plan (P4.x). Any `G53 G0 Z<max>` in Codex's procedures or post-processor notes may hit the same rounding refusal.
- **Next step** - Probing tab stays a placeholder until PR1-PR5. Next: Edit-tab file handling polish and a SIM GUI pass of the full resume flow.

### 2026-12-15 - Diagnostics: live HAL view

- **Changes** - Diagnostics has a read-only table of the `mill-gui` HAL pins: type, direction, whether each is linked to the signal of the same name, and the live value. An unlinked input is called out, because it reads as missing and never permits motion. Offline says there is no HAL instead of showing invented values.
- **Verified** - 147 offline tests pass. The SIM run checks that all 22 pins are linked. Two P8.4 fixture tests were added to SIM (17 in total): a G20 program and a G21 program reach the same machine point to within 1e-6 in, and an offset or touch-off entered while the interpreter is in G21 is stored in inches. Screenshot below is from the GUI attached to LinuxCNC 2.9.6.
- **Open questions** - None.
- **Next step** - Run from line needs a decision on the mill resume plan (owner). Meanwhile: probing placeholders stay as they are until PR1-PR5.

### 2026-12-15 - Help tab

- **Changes** - The Help tab has an operator guide with a searchable topic tree: modes, cold start, handwheels, overrides, Start/Pause, offsets, tools, running, units and troubleshooting. It also has a filterable mill G-code reference with mill examples. The reference has a column showing whether the offline mock simulates each code, computed from `machine/gcode_sim.py`. No lathe help or lathe codes were imported. The text describes only what the software does; hardware facts stay in Codex's documents. A test checks that every button named in the help exists with that label.
- **Verified** - 145 offline tests pass.
- **Open questions** - None. Which codes are accepted for production stays with P4.7.
- **Next step** - Live HAL view in Diagnostics.

### 2026-12-15 - Manual tool-change prompt (R14 implemented in SIM)

- **Changes** - An M6 now waits for the operator. A banner above the tabs names the tool, its comment, diameter and length, with "Tool is in: continue" and "Cancel (abort)". Confirm is refused while the spindle is commanded on, and motion and MDI are refused while a change waits. The SIM HAL implements the proposed R14 handshake: `iocontrol.0.tool-change` drives `tool-change-request`, `tool-prep-number` drives `tool-change-number`, and the GUI output `tool-changed` drives `iocontrol.0.tool-changed`. The GUI drops `tool-changed` once iocontrol drops the request (four-phase). With no GUI attached, a change never completes. The mock models the same wait and stops the spindle on M6.
- **Verified** - 141 offline tests pass. 15 SIM tests pass, including a real M6 that waits, does not complete on its own, completes on confirm and releases the handshake. The window still fits 1920 × 1080 with the banner showing.
- **Open questions** - R14 still needs Codex's safety review of the LIVE sequence: spindle stop, coast-down wait, and whether Z retracts to a change height before the prompt.
- **Next step** - Help tab, then a live HAL view in Diagnostics.

### 2026-12-15 - Tools and Offsets tabs

- **Changes** - The Tools tab shows the controller's tool table (number, diameter, length offset, comment) and the tool in the spindle with its active length. It can add, edit and delete tools, and do a manual change (`M6 T<n> G43`). The Offsets tab shows G54-G59.3, G92 and the tool length. It can set one axis or all three of any system (`G10 L2`), make a system active, and clear G92. New backend API on both backends: `set_tool`, `delete_tool`, `change_tool`, `select_wcs`, `set_work_offset`, `clear_g92`. Snapshots carry `tools` and `offsets`. In SIM/LIVE, tool edits rebuild `tool.tbl` from the live table (comments, pockets and other words kept, file permissions kept, atomic replace) and then call `load_tool_table()`. This is because `G10 L1` cannot add a tool and does not write the file at once. Tool edits are refused while a program is active and when `[TRAJ] LINEAR_UNITS` is not inch. The active work system is read live from status. The other eight come from the parameter file, which LinuxCNC rewrites on every interpreter synch (each row is labelled). `LiveBackend.close()` now removes the HAL component, and the window calls it on close. Without that, LinuxCNC's shutdown signals the GUI process.
- **Verified** - 135 offline tests pass. 15 SIM tests pass against LinuxCNC 2.9.6, including tool add/edit/delete through the file, tool change with length compensation, and G10 L2 with WCS select. The sim tool table is restored after the run.
- **Open questions** - R14 below: a manual tool change in LIVE needs an operator prompt. The sim loops `tool-change` straight back to `tool-changed`.
- **Next step** - Manual tool-change prompt (pending R14), Help tab, then Diagnostics HAL view.

### 2026-12-15 - Run tab, bundled fonts

- **Changes** - The Run tab is built, laid out like the lathe Run tab: a toolpath preview with a live tool marker and the current block highlighted, a read-only listing that follows the executing line, and state, line, run time, program units, feed, spindle and applied overrides. It shows the file the controller has loaded, not the editor text. It has no on-screen Start: Start and Pause stay on the panel. Single Block and Abort share state with the Manual tab. Run from line is visible but disabled, because a mill resume plan needs owner review first. Inter and JetBrains Mono (SIL OFL) are now bundled in `gui/fonts` and are loaded only when the system lacks them. On the Debian 12 machine PC, the packaged versions named in `runtime/README.md` still win, so the layout keeps matching the lathe. Windows CI had no theme fonts, and the fallback metrics pushed the window to 2867 px. The mock now enters step-wait when single block is switched on while paused, which matches LinuxCNC SIM.
- **Verified** - 106 offline tests pass, including 8 for the Run tab, after merging main eb66508 (R10 accepted, thank you). The window still fits with the system fonts hidden from fontconfig. Windows CI is green again on fbf8a07.
- **Open questions** - None new.
- **Next step** - Tools and Offsets tabs.

### 2026-12-15 - LiveBackend runs against a real LinuxCNC SIM

- **Changes** - The SIM profile in `config/sim/` now loads in LinuxCNC 2.9.6 (built from source in the cloud container, run as a normal user, headless with `MILL_HEADLESS=1`). HAL fixes: `jog-select` and `rapid-select` stay s32 logical codes and are converted to u32 for `mux_generic`. Rapid select now drives `halui.rapid-override` and holds the last valid value when the selector is open. Start and Pause edges are stretched to 100 ms, because halui polls and missed one-servo-period pulses. Software E-stop now latches: the sim enable is `estop-ok AND iocontrol.0.user-enable-out`. LiveBackend returns the task to MANUAL once MDI or a program is idle, otherwise the wheels stay disabled after any MDI. It refuses E-stop reset while I09 does not permit it (same as the mock), and it reports the requested rapid override.
- **Verified** - `tools/run_sim_tests.sh` starts LinuxCNC with `config/sim` and runs 12 integration tests, all passing: every GUI pin binds without disturbing signals, E-stop reset, power, homing, wheel jog at the knob scale, invalid knob disables the wheels with no replay, MDI and touch-off, Start as a request that the GUI dispatches, Pause holds position, Start resumes, single block steps one line per press, overrides and rapid select reach halui, abort, software E-stop, and an open E-stop chain forcing ESTOP. The offline suite passes (97, sim tests skip without LinuxCNC). The GUI attached to the running sim at 1920 × 1080 (screenshot below).
- **Open questions** - R11 to R13 below. They come from what the real HAL did.
- **Next step** - Run, Tools and Offsets tabs.

### 2026-12-15 - Window pinned to the lathe screen

- **Changes** - Same display contract as the lathe (Industry CAM `main_window.py`, ff97050): 1920 × 1080, 16:9, 96 DPI. The window is maximized on a 1920 × 1080 screen. On a larger screen it is fixed at 1920 × 1080 and centred, and it cannot be resized (owner request). On Windows, `QT_FONT_DPI=96` is set before Qt starts. Messages moved into the free right side of the tab row, as on the lathe. Long labels can no longer widen the window.
- **Verified** - At 96 DPI the window stays 1920 × 1080 on every tab, including with a long program path (`test_every_tab_fits_the_lathe_screen`, `test_pinned_window_is_fixed_1920x1080`). Screenshots were regenerated at 96 DPI.
- **Next step** - LinuxCNC simulation profile (`config/sim/`, in progress).


### 2026-12-15 - Runtime agreement and panel contract B adopted

- **Changes** - Merged main 47bec87. Root `requirements*.txt` are removed, and the mill now uses Codex's `runtime/` profiles. `tools/setup_mill_venv.sh` builds `.venv-mill` and `.venv-mill-test` from `/usr/bin/python3` with system site packages and `PYTHONNOUSERSITE=1`. The launchers clear `PYTHONPATH` and the Qt plugin overrides. The Windows bundle has its own pins in `packaging/requirements-windows*.txt`, constrained by `runtime/lathe-constraints.txt`. `machine/panel_decode.py` implements the decode contract. Feed and spindle pots now use two segments with 100 % at the center detent and calibrated low, center and high points. Selectors take exactly one stable contact. Rapid holds its last value between throws, and the jog selector inhibits and rebases. The mock starts at the center detents. Detent 4 is marked simulation-only.
- **Verified** - 93 tests pass on Python 3.11 with the lathe pins, including Codex's `check_mill_runtime.py --files-only`. A Windows pip dry run of the CI profile resolves the shared packages (packaging, Pygments, typing_extensions) at the lathe versions. The first Windows CI build, tests and exe smoke test passed.
- **Open questions** - R10. `runtime/requirements-test.txt` allows pytest-qt `>=4,<5`, but the validated version is 4.5.0. Codex, please pin `pytest-qt==4.5.0`. R7 is still open, because the hold-last-valid behavior for a persistently invalid rapid reading needs owner review.
- **Next step** - Build a LinuxCNC 2.9 simulation profile and the Run, Tools and Offsets tabs.


### 2026-12-15 - Windows desktop app and lathe-matched runtime

- **Changes** - Added a Windows desktop bundle (`packaging/`) that opens a mode picker with Offline and LinuxCNC Sim. It never offers Live. Runtime pins now match the lathe lock: Python 3.11, PyQt5 5.15.9, pyqtgraph 0.14.0 and numpy 2.4.5. The mill adds no runtime package the lathe lacks. `tests/logic/test_lathe_compat.py` enforces this.
- **Verified** - 78 tests pass on Python 3.11.15 with exactly those pins. A PyInstaller 6.22.3 bundle built and ran its offline demo on Linux. The Windows build runs in `.github/workflows/windows-desktop.yml`.
- **Open questions** - None for Codex.
- **Next step** - Jacob runs `packaging\build_windows.bat`, or downloads the workflow artifact, and opens the Offline shortcut.


### 2026-12-15 - Offline software foundation

- **Changes** - Working offline application with the Manual, Edit and Diagnostics tabs and placeholder Run, Tools, Offsets, Probing and Help tabs. Mock backend and prepared LinuxCNC backend. Explicit offline, sim and live launch. Hourly repository sync check in `tools/repo_sync_check.sh`.
- **Verified** - 73 automated tests pass headless on Python 3.13, PyQt5 5.15.11, pyqtgraph 0.14.0 and pytest-qt 4.5.0. Screenshots below come from the same build. No LinuxCNC, HAL or hardware was used.
- **Open questions** - See [interface requests](#interface-requests-for-codex). R1, R2, R4 and R5 block the SIM backend.
- **Next step** - Build a LinuxCNC simulation profile (P4.3) with `[MILL_GUI] PROFILE = sim` and run the same scenarios against `LiveBackend` in SIM mode.

## Launch

Machine PC (Debian 12, LinuxCNC 2.9.6), per [runtime/README.md](../runtime/README.md):

```bash
tools/setup_mill_venv.sh           # .venv-mill: isolated, system PyQt5/linuxcnc/hal visible
tools/setup_mill_venv.sh --test    # .venv-mill-test: disposable test env
./launch_gui.sh offline            # mock machine and simulated panel
./launch_gui.sh sim                # attach to LinuxCNC running config/sim/industry-mill-sim.ini
tools/run_sim_tests.sh             # starts LinuxCNC SIM headless: 38 integration + 9 rs274 tests (normal user, not root)
python tools/hal_lint.py           # with LinuxCNC and the GUI running: netlist checks (read-only)
./launch_gui.sh live --confirm-live   # not released, P6 and later
./run_tests.sh                     # headless suite
```

Windows dev PC: run `packaging\build_windows.bat`. It needs Python 3.11 and builds in its own `.venv-build`, so the lathe's Python is never touched. It creates three desktop shortcuts: Industry Mill 3040 asks for a mode, and the others open Offline or Sim directly. CI builds the same bundle (`.github/workflows/windows-desktop.yml`, artifact `Industry-Mill-3040-windows`). On Windows, Sim opens disconnected because LinuxCNC does not run there.

The mode is mandatory. There is no default. SIM and LIVE never fall back to the mock. A failed attach yields a disconnected window with every command locked.

## Architecture

| Path | Responsibility |
| --- | --- |
| `machine/units.py` | Inch-native conversion and formatting with the exact 25.4 factor. Increments are never rounded, so 0.001 in reads 0.0254 mm. |
| `machine/signals.py` | Logical mirror of register revision A, with ID, function, direction and signal name. No pins. A test fails if `io-register.md` changes. |
| `machine/jog.py` | Three wheel channels with their own origins, rebased on re-enable or reconnect. Incremental and Velocity modes share the knob. A mode change waits until the axes are at rest. |
| `machine/cycle.py` | Debounced Start and Pause. A Start press counts only after a release. Idle requests validation, pause resumes and step advances one block. Pause holds and never resumes. |
| `machine/interface.py` | Snapshot with mode, freshness, sequence number, state and fault reason. Every command gets a request ID and an accepted, rejected or timed-out result. Gating is shared by every backend. |
| `machine/mock_backend.py` | Offline machine with the simulated panel, program execution, homing, soft limits and fault injection. |
| `machine/live_backend.py` | Prepared and unqualified backend for SIM and LIVE. It checks the INI profile and locks all commands when the connection is lost. It reads panel and status signals through `mill-gui.<id>-<name>` HAL pins. |
| `machine/gcode_sim.py` | Rough reader for the mock and the preview. It is not the LinuxCNC interpreter. |
| `gui/` | Main window, ribbon with persistent mode banner and IN/MM selector, Manual tab, offline-only simulated panel, Edit tab, Diagnostics tab and placeholders. A single 20 Hz poll sends each snapshot to every page. |

GUI code never computes motion from wheel counts. The mock does that offline, and HAL will do it in SIM and LIVE.

## First demonstration (software-interface.md)

| Item | Status | Evidence |
| --- | --- | --- |
| Start offline in inches with a persistent mock banner. Show 0.001 in as 0.0254 mm without changing scale or issuing a command | Done | `test_starts_offline_in_inches_with_persistent_banner`, `test_metric_display_changes_labels_only` |
| Exercise each wheel, mode and knob position with no deferred counts after re-enable | Done | `test_each_wheel_incremental_scale`, `test_velocity_mode_*`, `test_mode_change_while_moving_is_pending_then_applied`, `test_no_deferred_counts_after_reenable` |
| Held Start, pause, single block, stale data, reconnection and command log | Done | `test_held_start_pause_single_block_and_command_log`, `test_start_held_from_power_up_is_not_a_press`, `test_stale_data_blocks_commands`, `test_reconnect_rebases_and_requires_fresh_start`, Diagnostics command log |
| Missing probes do not block manual setup. Editor work stays separate from controller state | Done | `test_missing_probes_do_not_block_manual_setup`, `test_validated_start_runs_once_and_edit_blocks_restart`, `test_edit_invalidates_preview_and_needs_save_to_load` |
| Test commands, limitations and requested interface changes | Done | This file |

## Screenshots

Offline mock, 1920 × 1080, regenerated by `tools/make_screenshots.py`.

| View | File |
| --- | --- |
| Manual, inches, homed, X and Y jogged with the simulated wheels | ![](../docs/img/claude-gui/manual-inch.png) |
| Same state in MM. Only the labels change | ![](../docs/img/claude-gui/manual-metric.png) |
| Edit tab with the demo program loaded and previewed | ![](../docs/img/claude-gui/edit-preview.png) |
| Validated start, then a feed hold from the panel. Wheels locked | ![](../docs/img/claude-gui/manual-feed-hold.png) |
| Run tab during the same hold: current line, tool marker, run time | ![](../docs/img/claude-gui/run-feed-hold.png) |
| Manual tool change prompt while M6 waits for T2 | ![](../docs/img/claude-gui/tool-change-prompt.png) |
| Tools tab: table from the controller, T2 in the spindle | ![](../docs/img/claude-gui/tools.png) |
| Offsets tab: G54-G59.3 and G92, editing G55 | ![](../docs/img/claude-gui/offsets.png) |
| Run from line: the confirmation shows the summary and the preamble | ![](../docs/img/claude-gui/run-resume-confirm.png) |
| Resume armed at line 12. The source listing is shown, Start is on the panel | ![](../docs/img/claude-gui/run-resume-armed.png) |
| Selectors on blank throws 5 and 6: wheels locked, rapid "Start blocked" | ![](../docs/img/claude-gui/manual-reserved-throws.png) |
| Help tab: topic search | ![](../docs/img/claude-gui/help.png) |
| Diagnostics register view and command log | ![](../docs/img/claude-gui/diagnostics.png) |
| I14 VFD fault injected. Wheels locked and turned counts discarded | ![](../docs/img/claude-gui/manual-vfd-fault.png) |
| SIM mode without LinuxCNC. No link and commands locked | ![](../docs/img/claude-gui/sim-not-connected.png) |
| SIM mode attached to LinuxCNC 2.9.6 running `config/sim`: homed, Y wheel turned 200 counts, demo loaded, rapid select 3 | ![](../docs/img/claude-gui/sim-linuxcnc-manual.png) |
| SIM: Edit tab Check with LinuxCNC's interpreter, Z overtravel found on line 8 | ![](../docs/img/claude-gui/sim-linuxcnc-edit-check.png) |
| SIM: Run tab gate, program loaded as snapshot 804f92c9, Start needs a Check | ![](../docs/img/claude-gui/sim-run-gate-needs-check.png) |
| SIM: same load after a real `rs274` check and subset scan: Start allowed | ![](../docs/img/claude-gui/sim-run-gate-passed.png) |
| SIM: Probing tab after a real Z-surface cycle: contact at machine Z -1.2345, proposed G54 Z shown before Apply | ![](../docs/img/claude-gui/sim-probing-measured.png) |
| Offline: tool length measured on the setter, T1 1.0300 vs table 1.0000, before Apply length | ![](../docs/img/claude-gui/probing-tool-length-offline.png) |
| Same session, Diagnostics: every mill-gui pin linked, live values | ![](../docs/img/claude-gui/sim-linuxcnc-diagnostics.png) |

## Interface requests for Codex

Proposed only. Register rows stay unchanged until Codex accepts each request.

| # | Rows | Request |
| --- | --- | --- |
| R1 | I09, I14, I16–I17 | Define how a status input is known to be valid, separately from its level. Options include a supervised loop, a hm2 watchdog or a Smart Serial fault. The GUI treats unknown as blocking. Also confirm the active level for each row. The code currently assumes I09 high means OK and I14 high means fault. |
| R2 | P05, P06 | Answered by panel contract B and review C: one-of-six contacts, throws 5-6 reserved, implemented in `machine/panel_decode.py`. |
| R3 | P00–P02 | Confirm the 7I73 counter delta width and service interval. `WheelChannel` already handles a wrapping modulus. |
| R4 | I10 | Decide who owns single block in SIM and LIVE. Proposal: a HAL bit `mill-gui.single-block`, with HAL advancing one block on Start. |
| R5 | I10 | HAL exposes a debounced idle-start counter as `mill-gui.start-request` (s32). The GUI validates it and dispatches `AUTO_RUN` once. HAL keeps resume and step. |
| R6 | I17 | If MACHINE READY is fitted, decide whether it becomes mandatory. It is optional and non-blocking today. |
| R7 | P03–P05 | Decide what happens when an override reading is invalid. The mock holds the last valid value and flags it. Alternatives are a forced hold or a minimum value. |
| R8 | Profiles | Add `[MILL_GUI] PROFILE = sim\|live` to the future industry-mill INIs so the GUI can refuse a mode mismatch. |
| R10 | Tests | Pin `pytest-qt==4.5.0` in `runtime/requirements-test.txt`. It is the validated version. |
| R11 | I09 | The E-stop chain must AND the external E-stop with `iocontrol.0.user-enable-out` (or use `estop_latch`). Wired straight to `emc-enable-in`, a software E-stop does not latch: LinuxCNC drops to OFF and never reports ESTOP. The sim does this now. |
| R12 | All `mill-gui` inputs | HAL rule found in SIM: a signal with no writer takes the value of the first pin linked to it. Every signal the GUI reads must have its writer (or another reader) linked before the GUI attaches, or attaching resets it to 0. This is what reset `estop-ok-valid` in the first sim run. |
| R13 | I10, I11 | Pulses into halui (`program.pause`, `resume`, `step`) must be wider than halui's poll interval. The sim uses `edge` with `out-width-ns = 100 ms`. |
| R14 | Tool change | Define the manual tool-change handshake for LIVE. Proposal: `iocontrol.0.tool-change` drives a GUI input `mill-tool-change-request`, the GUI shows the requested tool and asks the operator to confirm, and a GUI output `mill-tool-changed` drives `iocontrol.0.tool-changed`. Spindle stop and Z retract before the prompt need Codex's safety review. Until then the sim loops the request back. |
| R15 | Tool change | For any LIVE config: iocontrol accepts `tool-changed` as a level, so qualify the operator acknowledgement in HAL. Proposal, as in `config/sim/mill-panel-sim.hal`: `edge` (rising) on the GUI output sets a `flipflop`, NOT `tool-change` resets it (reset wins), and the latch drives `iocontrol.0.tool-changed`. The GUI reads it back as `tool-change-acked` and refuses to prompt without it. SIM test 27 fails without this. |
| R16 | P05, P06 | Whatever HAL decodes the six-throw selectors on the machine must map 0, 5, 6 and any out-of-range value to "invalid" explicitly. `mux_generic` clamps to its last entry, which was 100 % rapid in the first sim. |
| R17 | I12, I13 | GUI output `probe-select` (0 none, 1 work, 2 tool); HAL passes only the selected device to `motion.probe-input`; `probe-fault` aborts via halui (PR1). **Accepted by Codex; built in SIM.** |
| R18 | I13 | Tool setter settings in INI `[PROBE]`: `SETTER_X`, `SETTER_Y`, `SETTER_ZERO_Z`, `SETTER_SEARCH`, plus `SETTER_REF_TOOL` and `SETTER_REF_LENGTH` for calibration (proposal only, no automatic writes). SIM: 14.5, 10.5, -3.5, 2.6, T98, 3.0. **Accepted by Codex; built in SIM.** |
| R9 | P06 | Specify the jog response at each detent before live testing. The placeholder values are in `machine/jog.py`. Travel, velocity and acceleration placeholders are in `machine/constants.py`. |

## Reuse log

| Source | Revision | Mill file | Changes |
| --- | --- | --- | --- |
| Industry CAM `gui/colors.py` | ff97050 | `gui/colors.py` | Docstring only |
| Industry CAM `gui/edit_tab.py`, with `GCodeHighlighter`, `LineNumberArea`, `GCodeEditor` and `FindReplaceBar` | ff97050 | `gui/edit/editor_widgets.py` | Y and J added to axis-word highlighting. `replace_all` returns a count. Lathe `EditTab`, the conversational pipeline and the sim viewer were not copied. |
| Industry CAM and prototype `gui/unit_state.py` | ff97050 / ea7aee6 | `gui/unit_state.py` | Per-window instance, `about_to_change` resolves edits first, and conversion is delegated to `machine/units.py` |
| Prototype `machine/interface.py`, `factory.py`, `mock_backend.py`, `live_backend.py`, `constants.py` | ea7aee6 | same names | Rewritten to the revision A contract. The pattern is kept: `machine` package, poll then snapshot, mock and live split. Replaced: silent live-to-mock fallback, bool results, prototype 7I96S assumptions and metric jog increments. |
| Prototype `gui/main_window.py` and `manual/` | ea7aee6 | `gui/main_window.py`, `gui/manual/` | Shell, dark palette, 1920 × 1080 target and sectioned 44 px layout kept. On-screen jog buttons and arrow-key jog dropped in favor of the physical wheels. |

Both donor repositories belong to the owner, and nothing is redistributed. Not carried over: lathe HAL and pin maps, X/Z joint order, compound slide, vernier loops, diameter mode, turning code and the prototype's DXF and conversational engine.

## Limitations

- The mock is not LinuxCNC. Its G-code reader ignores canned cycles and cutter compensation. A preview or mock run proves nothing about a program.
- `LiveBackend` is tested against LinuxCNC 2.9.6 in SIM only, with HAL signals driven by `halcmd`. It has never seen the 7I95T, the 7I73 or the real panel. Probing is not qualified.
- PyQt5 5.15.9 with pyqtgraph crashes on Python 3.12. The lathe pin is for Python 3.11, which is what Debian 12 and the Windows build use, so the mill is fine. Only the cloud container needed PyQt5 5.15.11 for one screenshot, because its LinuxCNC build uses Python 3.12.
- The Probing tab is a placeholder. Run from line refuses programs it cannot reproduce (see the resume entry). The tool-change handshake (R14) is proven in SIM only. Probe and Measure always refuse with "not qualified".
- All travel, speed, override and knob values are placeholders.
