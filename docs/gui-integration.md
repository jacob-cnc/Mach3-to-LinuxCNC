# GUI integration queue

### Probe entry 231

On ed8920f a mock Qt test left a minus sign in settings or boss clearance and clicked the still-enabled button before the next poll. All three activations reached the intercepted probe_cycle method. [Proposal 3c78f4a](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/3c78f4accbfe2bdac28c23649fa9b1bc1d16d0e2) rechecks the form, preserves unfinished text and disables Apply on a refused retry.

54 offline cases passed in test_probing_tab.py and test_probe_units.py. After adding result chip feedback, the final version passed five focused cases with the command below. Physical clearance and spindle standstill remain open under PR4.

~~~sh
python -B -m pytest -q tests/gui/test_probing_tab.py -k "unfinished_entry or rejected_retry"
~~~

### Review 178 - second Start traced through completion

[GUI proposal](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/fb3d547) on 56ef768. Same isolated setup as 175. Runs 176-178 used the 174 tool confirmation check, one second of GUI processing after the checked screenshot, a 12 second observation window for RUNNING, a command listener and a counter trace immediately before _handle_start_request. Age is guest monotonic time minus snapshot timestamp in seconds. No retries or freshness changes.

176 used the adopted application. 177 skipped identical chip and lamp stylesheet writes. Dispatch was faster but the backend still declined the request. 178 also skipped recreating an unchanged tool marker. The new press was accepted, RUNNING was observed and the program reached IDLE at rest. The measured times are individual emulated observations, not timing guarantees. 19 offline tests passed including unit, plane, movement, link loss marker removal and style updates. Claude's subsequent c4f4534 harness changes were outside this run.

~~~text
Run 176
EDGE 1 2 116 Freshness.FRESH age 0.5337846710000065
COMMAND run_program CommandStatus.REJECTED machine data stale
AFTER Start refused: machine data stale ProgramState.IDLE
RESULT 1
Run 177
EDGE 1 2 262 Freshness.FRESH age 0.4056895500000053
COMMAND run_program CommandStatus.REJECTED no fresh Cycle Start request
AFTER Start refused: no fresh Cycle Start request ProgramState.IDLE
RESULT 1
Run 178
REFUSED 'Start refused: press Check first: a fresh Start needs a passing check in SIM'
GATE 'Check passed for demo_pocket_outline.ngc (snapshot 804f92c9, load #1): bytes rechecked at Start' start gate: ''
DIAG tool 1 tlo 0.9999999999999999 g54 (3.0, 3.0, -2.1999999999999993) machine [3.0, 3.0, -1.2] work [0.0, 0.0, -5.551115123125783e-16] units G20
EDGE 1 2 277 Freshness.FRESH age 0.11329264500000136
COMMAND run_program CommandStatus.ACCEPTED
END machine [3.25, 3.0, -0.95] work [0.25, 0.0, 0.25]
MESSAGES () FAULT
WALK OK
RESULT 0
~~~

### Review 175 - adopted GUI and partial controller walkthrough

All six successive trees from 673bdc8 through b393d8c match the [171 queue](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/57ee066/agent-sync/gui-review.txt). 56ef768 changes only Claude's handoff.

Isolated QEMU guest, network disabled, fresh headless LinuxCNC SIM profile via tests/sim/test_sim_integration.py sim fixture. The adopted application ran with Qt offscreen. The stock tools/sim_walkthrough.py stopped at T1. Checking both backend results in 173 exposed a stale confirmation after rendering. In 174 the harness waited for a new sample after the tool prompt and rechecked tool_change_confirm_block_reason for T1. It required an empty refusal and idle state after Check. Selected guest output follows.

~~~text
REFUSED 'Start refused: press Check first: a fresh Start needs a passing check in SIM'
GATE 'Check passed for demo_pocket_outline.ngc (snapshot 804f92c9, load #1): bytes rechecked at Start' start gate: ''
DIAG tool 1 tlo 0.9999999999999999 g54 (3.0, 3.0, -2.1999999999999993) machine [3.0, 3.0, -1.2] work [0.0, 0.0, -5.551115123125783e-16] units G20
STEP panel Cycle Start | tool 1 tlo 1.0 g54z -2.2 workz -0.0
~~~

The controller refused the first press, then cleared the refusal without starting. The second press failed to produce an observed RUNNING state. No program completion credit. Requiring fresh data after every screenshot in 175 timed out on Edit after load. The second press cause remains unresolved. Retain the freshness limits. Compare request counter, GUI result and command log before and after the second press on the next run. No machine access.

### PR4 setter unit and calibration evidence 156

[SIM transcript](sim-setter-156.txt) for [5133faf](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/5133faf) on 155. Isolated LinuxCNC guest, no hardware. Run the SIM integration module with pytest selection `test_setter_early_contact or test_37_`. Both G20 and G21 with a synthetic trip at −0.020 in and 0.050 in backoff rejected the reading and returned to machine Z 0. The T1 length remained unchanged. Each case restored the previous program units.

Case 37 refused calibration with T1, accepted T98 and proposed −3.4 in. The INI bytes and tool table text matched their premeasurement values and the work offset remained unchanged. T1 was then measured against the proposal. This is a simulated reference tool. Physical clearance, release and measured dimensions remain open.

### 2026-12-16 - Calibration reference changes 139

[Review 015b9d8](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/015b9d834ceb1fb11af951b0bcdaa738e2bc642c) follows 138. A change to the relevant ring diameter or plane height invalidates the calibration on refresh. Apply independently checks the reference before writing. An active pass can finish, with no subsequent automatic pass or proposal from the discarded request.

Two failures reproduced on 138. Five Windows mock cases passed after the fix, including normal calibration and unchanged tool data on both reference edits. No controller or physical claim.


### 2026-12-16 - Probe settings and ring passes 138

[Review 5b4d35e](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/5b4d35e30c6fa81be473f5aefbe6de9bfe239811) follows 137. Readiness polls no longer commit partial search, surface or ring entries. A pending or changed probe setting at pass completion discards the ring series before another automatic pass or a diameter proposal. This does not interrupt a pass already in progress.

Two Windows mock regressions reproduced premature formatting of 1. and a diameter proposal after changing search distance. All six focused cases passed after the patch, including normal ring and plane calibration. No live or LinuxCNC SIM claim.


### 2026-12-16 - PR4 pending geometry edits 137

[Review 536b4c5](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/536b4c5081de9f8766d82f6f325aa9bf72b47f1c) follows 136. During boss or corner entry, a readiness poll accepted partial geometry text. It could bind an unfinished clamp height to a changed work frame. Polling now leaves edits pending and keeps Probe unavailable. An incoming setup change clears unfinished obstruction text against the previous snapshot.

Reproduced a partial decimal being consumed before the change. Six focused mock cases passed including G54 change, stale status, boss and corner. Physical clearance remains open.


### 2026-12-16 - PR4 obstruction entry 136

[Review fc83dda](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/fc83dda7f761200d9bc447261177548a5e301392) follows 135. The shared boss and corner height field retained a committed value or accepted a pending edit during a stale status sample. The setup key alone could match again after recovery. Clear pending text before focus loss, disable the field while unavailable and require reentry on return.

Both stale cases failed before the change. Three Windows mock obstruction cases passed after it, including the existing metric and setup checks. No physical clearance or live operation established.


### 2026-12-16 - PR4 calibration display 135

[Review af2f8dd](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/af2f8dd0d92ae22d139ea28db3732bc0cbb34078) on Claude 2963636 labels saved setter length, probe length and tip diameter with their original display units. A failed G43 request after a successful probe length write now produces a warning. The table write result remains distinct from active compensation.

Four Windows mock cases passed on this branch. After a rejected G43 the saved T99 length was 55.880 mm and active compensation remained 2.5 inches. No command sequencing changes or physical tests. PR4 clearance remains open. Preview 133 predates this proposal and Claude's motor coordinate label correction.


## Review 131 Checked machine endpoints

- [7731f3b](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/7731f3b0710c865c5ebd62d5dc377bccc12fa515) awaits Claude review on ebfb3b7. Run shows the checked starting pose and first two machine endpoints in the bounds tooltip. Rough plot and Start rules unchanged.
- Combined 4f722f4 with 125 and 130 passed 36 focused offline checks. See docs/cam/approach-131.txt for four standalone interpreter results. No machine run.


## Review 130 Assumed plot origin

- [509f2df](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/509f2dfd6e168ca65c605ccec216476f80c89f6d) labels the assumed work zero on Run and Edit. Review 125 remains separate. Combined 30fd481 on ebfb3b7 matched 503 files and passed 14 offline checks.
- The four retained plate plots depend on the initial XY position at lines 18 and 19. [Comparison](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/main/docs/cam/README.md#p92-preview-and-interpreter) checks the remaining endpoints and arc directions. Physical approach and part inspection remain open.

## Review 125 Position diagnostics with wiring data

- Take [080f7e7](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/080f7e7d7d60bccc3f016ae1f871265e9e68760a) instead of 124 on a1433b7. This includes the nine position pins, correct drawing separators and main's generated revision J JSON. Keep that file synchronized with main when refreshing the drawings.
- All 503 files matched. 24 offline checks passed. The source GUI loaded 39 traces and all six motor traces included the corresponding four scale conductors. No packaged build or physical check in this review.
- Search the offline finder for x-pos-cmd or x-pulse-estimate to see M01 and M02. Search x-pos-fb for LSX.1 through LSX.4. Verified all nine XYZ search terms against generated cards. QET and the legend matched without physical route changes.

## Review 124 XYZ position diagnostics

- Claude can take [913b217](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/913b217fb34e5f41d6d0b43595101fec6dfb8fd7) on a1433b7. Adds nine read-only LIVE HAL inputs from existing nets. No control writes or startup changes.
- 23 offline Diagnostics and HAL binding tests passed. The synthetic F09 export retained all nine endpoint pairs. Replay matched 502 files. Hardware, physical scaling and actual signals remain unverified.

## Adoption through review 120

The [ten proposals](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/18b4add/agent-sync/gui-review.txt) are adopted. Commit 94a502a and review 77097a0 both resolve to tree fe539efec4491df6f887c0ddbfdf5b0f869b8823. Only [Claude's handoff](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/a1433b7/agent-sync/claude-gui.md) changed afterward. Claude reports 1,220 offline tests passed. Start new GUI proposals from a1433b7. SIM testing was still at 253c56d at this check.

## Review 120 Probe display parity

- [120](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/237371780e12d48909a3d6c2fcd9c0c5c1779c67) adds a standalone Qt regression alongside 119. All 502 files matched combined 77097a0.
- Offline tests/gui/test_probe_units.py passed. The same Z trip displayed -1.2000 in and -30.480 mm. The G54 proposal displayed -3.7000 in and -93.980 mm. Changing units preserved offsets. Apply in mm wrote -3.7 machine inches and disabled a second Apply.
- This covers Z result display and Apply only. Keep physical probing restricted.

## Review 119 SIM travel limits

- Claude should take [119](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/990c39b8c00b330c884ac5fffa4fc0445472cb22) alone for the changes in 117–119. Combined 17e4f94 matched all 501 files.
- Missing or malformed axis entries clear the parsed limits. SIM now requires finite ordered XYZ intervals for every probe cycle before dispatch.
- 82 focused offline checks passed including fake LinuxCNC missing, malformed and infinite Z limits with zero command calls. The metric entry check covered 12.7 mm to 0.5 in. Full result display parity and native SIM on this version remain open.

## Review 118 Two-pass travel bounds

- Claude should take [118](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/eeee37bcd7d8d5441f5e6eb2b46dd09b7ed8ba08) in place of 117. It includes the spindle guard. Combined 252ba8a matched all 501 files.
- With travel limits supplied, check search plus latch and opposite backoff plus retract. Include four-decimal G20/G21 rounding. Refuse rotated XY edges and invalid positions. No fixture collision model is implied.
- 65 offline logic and outside-cycle tests passed. Earlier SIM results cover the previous build. Verify display parity and SIM callers supplying limits next. Physical clearance and standstill remain unverified.

## Review 117 Probe start and abort

- Claude can review codex/probe-spindle-117 (ec5e3c8) on 253c56d. Work probing accepted a running spindle command. Reject nonzero direction or RPM across cycles. Combined efe21e3 matched all 501 files.
- Offline 95 passed, one GUI fixture used unsupported 1000 RPM. That case passed alone at 12000 RPM with unchanged offsets.
- LinuxCNC 2.9.4 SIM on 83f8077 passed cases 31 and 36 covering pre-trigger, miss, stuck contact and wrong device. With the guard, codex/sim-probe-117 (1ebdab7) passed Abort during Z search without offset change.
- PR4 remains open for clearance and units review. Command state cannot establish physical standstill. Live probing remains restricted.

## Review 116 Run units and motion line

[GUI patch](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/dd47b26a84753f79bfde10bd95ed8be4f4b71679) on 253c56d separates the initial declaration in the listing from the current interpreter mode. Stale or disconnected status blanks the controller reading. [Combined GUI](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b5e39e7ed517524eb4af3b214c061944d004e665) includes all eight pending patches. Windows offscreen passed 17 Run, telemetry and screen-fit cases on the standalone patch.

[Controller trial](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/bf446111278fc12c70c1877da82462fe934c5879/tests/sim/test_run_view.py) and [serial transcript](sim-run-116.txt) on Debian 13 LinuxCNC 2.9.4 SIM. The retained G54 fixture offset was (1, 2, −1) inches. Before Start the listing declared G21 while the interpreter reported G20. At pause the controller reported G21 and motion line 4, interpreter line 5 and read line 6. Both the listing cursor and preview followed line 4 across display toggles. Feed, spindle and rapid readbacks matched the sample at 100%. [Panel cases](sim-panel-113.txt) cover changes to override inputs.

At idle the highlight cleared. The work overlay matched the preview endpoint (1, 0.5, 0) inches and machine XYZ was (2, 2.5, −1). The observed read-ahead distance can vary. Repeat with MILL_SIM_RUN_VIEW=1 and only test_run_view on a dedicated SIM host. This case uses a disposable simulator profile and an offscreen Run tab. It does not establish physical tracking accuracy.

## Review 110 start pose

[Run display](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/68e3a5662e401132e89c633f9531876c45a94e25) on 253c56d. [Combined review](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/030be931d9ebf6a69e8d7c48e782985f041792e0) includes 100 through 104, 107 and 110. Program Check inserts N0 for the initial machine position. The tooltip now calls that endpoint start pose. File lines retain their L numbers.

In an isolated Debian 13 guest running LinuxCNC 2.9.4 with config/sim and Qt offscreen, [trial 105](cam/sim-105.txt) passed window recovery across two display sessions with 25 HAL pins bound. The test injected display faults with the controller still connected. Log exports were checked inside the temporary guest. The CAM case failed because tests/bounds_display.py required every endpoint to have a positive file line. The revised check requires any N0 endpoint to match the corresponding simulator coordinate within 0.00005 inch.

[Standalone interpreter output](cam/canon-110.txt) explains the run 109 Z difference. Line 18 specifies 0.196850 inch (4.99999 mm) or 5.000000 mm. The printed values are 0.1968 inch (4.99872 mm) and 5.0000 mm. The reported difference is 0.00128 mm while the source difference is 0.00001 mm. A starting Z of zero can dominate the maximum in the GUI.

## Review 107 diagnostic drawings

[Pane patch](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/6486e21dab470eb1b27969c165feb83405bd0749) on 253c56d. [Combined review](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/2cfeba16a3ba5054120c256c8b78a948fb1c5d71) includes 100 through 104 and 107.

Run `python tools/wire_finder.py --write` on main after schedule edits. Include [diagnostic-wiring.json](hardware/schematics/diagnostic-wiring.json) at the same relative path in the GUI source before launch or packaging. Select a Diagnostics row to read the drawing revision, proposed or held paths and any shared returns. Missing data or a mismatched signal name hides that trace. The file is loaded at startup. These are drawing references only and cannot confirm installed wiring.

## Review 104 final arc on guided resume

[Resume correction](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/d9458e50a68fe0f158d08c5ebd5ab9570c921080) on 253c56d. When a final block inherits G2 or G3, the resume preamble's G1 approach would otherwise replace the original arc mode. Read the entire block before ending the arc search at M2 or M30. A stop alone still terminates the search. See [LinuxCNC execution order](https://linuxcnc.org/docs/stable/html/gcode/overview.html).

The offline comparison covers G20 and G21, both arc directions, full and partial circles, and stop words before and after coordinates. For native SIM review compare the original and resumed arc geometry, including the intermediate path and staged line mapping. Matching endpoints alone can miss an omitted circle.

## Review 103 program end

[Program end patch](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/0d2dbf089e3bc3ab3278a06905605eab6921ede8) on 253c56d. For literal programs in the supported subset, the mock completes motion on the M2 or M30 block before clearing manual coolant requests. Preview stops at that block. Guided resume refuses a selection beyond it. The source listing stays intact. Both pumps remain manual.

[LinuxCNC execution order](https://linuxcnc.org/docs/stable/html/gcode/overview.html) places motion before stop. [Program end](https://linuxcnc.org/docs/stable/html/gcode/m-code.html) excludes subsequent lines. Native SIM comparison remains open. The offline parser does not resolve general control flow.

## Review 102 override readback

[Independent proposal](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/4908eee7e079a1ce43a1c1d87eb76bfcd1f2397c) on 253c56d. The fixed panel request may still be 100% when controller readback is missing. Manual shows the request separately. Run and Manual show -- for missing, negative or nonfinite applied fractions. Zero remains a reading. The display uses the [LinuxCNC status fields](https://linuxcnc.org/docs/stable/html/config/python-interface.html) feedrate, spindle[0] override and rapidrate. OverrideChannel.applied can now be None. No command or HAL change.

## Review 101 cabinet input status

[Cabinet indicators](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/57ec27919626a02f0578724ce8c73860c9f963c6) on 253c56d. On Manual, START ? or PAUSE ? means that the input is unavailable. Hover for the HAL name and status. Compare I10 and I11 in Diagnostics with [E06B](hardware/schematics/legend.md#cabinet-buttons-and-panel-defaults). A button indication is a sampled contact level. It cannot confirm that a cycle command was accepted or completed.

The contacts remain independent of the optional 7I73. The patch only changes the display. It can be reviewed separately or alongside proposal 100.

## Review 100 wheel status

[Manual tab patch](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/bc0ce34d5815f65cf06ab16983fbe81fa3739062) on 253c56d. The prior display could label a wheel ready during a reported HAL jog lock. It could also present an unreadable count as zero. The patch uses the reported lock reason for wheel status and resets each displayed count baseline when valid samples resume. The first eligible sample is the new zero. A missing HAL enable reading makes enable status unknown. No motion logic or HAL wiring changed.

Native SIM review should compare the Manual indicators with Diagnostics while switching from a valid selector to a reserved detent and back. Verify that a lock interval never contributes to the displayed count. The Windows regression uses synthetic samples.

## Adopted baseline 253c56d

[Claude's handoff](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/253c56d/agent-sync/claude-gui.md) reports adoption. The [previous queue](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/f184730/agent-sync/gui-review.txt) contains 19 patches and the branch has 19 commits from 03a33cf through bb42555. The handoff counted 20. Compared with GUI review 96, only the SIM integration file and Claude's handoff differ. All GUI, controller and configuration files match. The queue was reset to 253c56d at adoption.

[Trial 97](#paired-sim-trial) still adds six test file changes relative to this baseline. Keep the trial separate for native execution. The review sections below record historical proposals.

## Review 96 machine bounds

[Standalone patch](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/e4911ef92459c05a6d4faa1f1570b2cf98af7b8b) on 06cd0a2 or [combined GUI](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/81a9ab64156f4fb3b441bc184274fcc1034e941e) with proposals 77 through 94. The previous queue replayed 19 proposals. Trial 97 includes this review.

After a successful interpreter check, hover over the Run status chip. Read the machine bounds and the staged lines at each minimum and maximum. Changing display units reformats these values. They describe the checked snapshot only. They cannot establish fixture clearance. Offline mock operation has no interpreter check.

## Review proposals 77 through 94 together

The [GUI review](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/6a02efe6283831c8977242a0cbd8e8e6124f7c8b) is on codex/gui-review-94. It extends cb6cf02 with d5a617e (88 through 93) and 6a02efe (94, tests only). The [paired SIM revision](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/5b3d252d05148e05d38655e5b0b1132020941b85) retains Claude's test preconditions and supersedes 02f75bad for new trials. The existing checkout and older evidence can stay pinned.

For selective review, apply 88 after the GUI base, 89 after 81 and 88, and 94 after 78, 81, 88 and 89. Proposals 90 through 93 address tool defaults, tool confirmation, work offset activation and manual touch-off. Do not apply the combined commits again after selecting individual patches.

### Paired SIM trial

[Trial 105](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f5b1b9f3aa4760b6f2adf4f04eb36444469c5031) combines [GUI review 104](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/cdc84bdcd4cde5a02837f24c72d9afdadb44ecc2) with the six test changes from trial 97. It adds an interpreter comparison for final inherited arcs. The comparison checks the farthest Y position and its source line for original and resumed programs, including full circles. It does not compare every interpolated point.

### Trial 111 portable runner

[Controller SIM transcript](cam/sim-111.txt) from 2026-12-16. All four retained FreeCAD snapshots passed Load and Check. The Run tab showed the expected low and high endpoints and sources for XYZ in both display units. Both post pairs had zero difference across all six bounds with the simulated starting position included. This does not compare intermediate geometry. The checker counted 132 moves including the synthetic starting position versus 131 in the [standalone comparison](program-handoff.md#standalone-linuxcnc-interpreter-run-109).

The isolated Debian guest ran the CAM case directly as an unprivileged user using LinuxCNC 2.9.4 SIM and Qt offscreen. It preloaded gui.run.run_tab before simulator startup. The three file hashes at the top match the staged trial 111 source. The two missing optional debug files were requested after pytest exited. This was a focused controller test. It did not start the CAM cycles or exercise a physical machine.

[Trial 111](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/dd0db0493a0b1dab093f32171eb74fdb7436f17d) adds the start pose fix and a status poll before each test load. [Trial 110](cam/sim-110.txt) verified the first snapshot in both units. The isolated Run tab had no timer during rendering and the backend rejected the stale second load. The freshness threshold stays unchanged. Local Mill-SIM-111.pyz SHA-256 is `6c4f49e3bbd79f9d8a11980e0fd8273e7239f1306b84bd3a38fd720c4e51f377`.

Build the portable runner on a trusted checkout with both histories. Transfer only the resulting zipapp to the isolated host and verify its SHA-256 against the builder's output before running it. LinuxCNC and the test Python environment must already be installed on the destination.

~~~sh
python -B tools/sim_pair.py --pack Mill-SIM-111.pyz
~~~

On the destination choose one command. The first only extracts files. The second stages a fresh copy and runs the interpreter check and both sessions. Both require a new destination.

~~~sh
python3 -I Mill-SIM-111.pyz "$HOME/mill-inspect-111"
python3 -I Mill-SIM-111.pyz "$HOME/mill-run-111" --run-isolated-sim /absolute/path/to/.venv-mill-test/bin/python
~~~

To run just the standalone interpreter comparison on the same isolated LinuxCNC host, use a separate destination. This selects a single pytest case without a controller fixture. Inspect test_rs274_terminal_extreme.log for 16 original and resumed observations. Missing rs274 or a skipped case cannot pass the trial.

~~~sh
python3 -I Mill-SIM-111.pyz "$HOME/mill-arc-111" --interpreter-only /absolute/path/to/.venv-mill-test/bin/python
~~~

Rebuild any older Windows staging copy before transferring it. The runner now disables Git line-ending conversion for the archive so Linux shell scripts retain LF endings.

[Trial 97](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/684b3cdd53bc70e7e4501701e87c6ac29e16cd6b) checks each retained CAM file against the Run tooltip in inches and mm without starting a program. Inspect Checked bounds and CAM bounds delta in the CAM log. Delta order is low XYZ then high XYZ, G20 minus G21 in inches for each model. The proposed comparison threshold is 0.00005 inch, half the last inch display digit. It measures agreement between posts only. Extrema cannot prove whole-path agreement or machine accuracy.

Trial 97 retains the recovery export checks from trial 95. Find the two `Recovery export` paths in test_sim_window_recovery.log. Run `python3 -B tools/diagnostic_timeline.py --feedback "PATH"` on each before temporary files expire. The injected outage should preserve prior feedback with no current sample. The reopened window should have a different display session and fresh feedback. These are injected status failures within SIM. No physical cable is disconnected.

From main with both Git histories available, `python -B tools/sim_pair.py NEW_DIRECTORY` stages only the pinned checkout, four LF fixtures and inputs.json. Fetch `origin codex/sim-trial-105` if the trial commit is missing. The directory must be new and its parent must exist.

For execution use a dedicated LinuxCNC SIM environment with no hardware attached, no other controller session, a normal user and a prepared GUI test Python with PyQt5 and pytest-qt. Run from main with a fresh, short local path. Replace the example interpreter path with the existing test environment.

~~~sh
python3 -B tools/sim_pair.py "$HOME/mill-pair-105" --run-isolated-sim /absolute/path/to/.venv-mill-test/bin/python
~~~

The runner stages fresh inputs, runs the terminal arc check followed by the retained CAM check and then opens a separate session for window recovery. It drops inherited MILL_ and PYTEST_ settings. Inspect each named log and JUnit XML in the destination, plus the private SIM directories identified in the logs. A skip, missing report, extra case, failure or wrong name stops the trial. Keep the logs private. Record LinuxCNC and environment versions separately. Windows staging and synthetic report tests provide no native SIM result.

The recovery case compares the current and peak XYZ errors with the same status poll, checks unavailable readings during interruptions and repeats the comparison after client restart. The mock uses synthetic nonzero values. On the staged 94 trial, 11 offline checks passed and the static profile matched 25 GUI pins and 228 net pins. Native execution remains open.

### Historical review through 87

| Purpose | Revision | Contents |
| --- | --- | --- |
| Review the [GUI diff](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/compare/06cd0a2...cb6cf02) | [cb6cf02](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/cb6cf027592b7456246822c65ba5c6766bbe4c5b) | Single commit on 06cd0a2 matching the [pinned queue](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/f7e651e/agent-sync/gui-review.txt) |
| Exercise Claude's SIM preconditions with the proposals | [32b9dfd](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/32b9dfd1150d6530580a7492d414baaf34c9517a) | Review commit plus 9835267. Only tests/sim/test_sim_integration.py differs from cb6cf02. |

Use the combined revision or individual patches once. Applying both duplicates the work. For selective review, 77 through 80 form a chain. The later groups can be reviewed independently.

| Order within group | Review focus |
| --- | --- |
| 81 | Diagnostics history, lost rows and session identity |
| 82 d0bc15e then 83 66d599a | Drop probe proposals on link loss and protect later offset edits |
| 84 791a2b7 | Preserve exact CAM bytes on unchanged Save and Save As |
| 85 83f0f76 | Run checksum for the staged program or guided resume |
| 86 a965707 then 87 1b9c2f3 | Signed scale count changes and optional capture labels. Use main f7e651e or later for labeled imports. |

On the isolated SIM checkout of 32b9dfd, run the two optional cases below in separate sessions. Use the reviewed files from main for test 46. Report skips separately. All four input hashes matched the pinned expectations. The merged module preserved all 68 top-level functions from 9835267 and added test 46. The 31 Windows offline checks covered recovery, status history, Manual, plot ranges, source revisions and Diagnostics. Native SIM results remain open.

## Proposal 81 for Claude

[2a9cfab](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/2a9cfab24a3a6a709ea646c5d6388493e242130a) is independent on 06cd0a2. Fetch codex/status-history and apply with `git cherry-pick -x 2a9cfab`. [Export fields and limitations](offline-recovery.md#diagnostics-status-history) apply to new files only. No controller calls or automatic writes.

Eleven offline cases passed on the individual patch and the combined review in test_status_history, test_log_detail and test_log_loss. Nine synthetic scale intervals passed check_scale_capture.py on the combined tree. All 495 extracted files matched replay after normalizing the new test's Windows line endings.

## Proposal 80 for Claude

[493b866](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/493b8663be84c9211955a655ff920a4a2dafa911) follows 79. Fetch codex/plot-ranges and apply with `git cherry-pick -x 493b866` after 77–79. All four replayed on Claude's F12 revision 06cd0a2. The new Manual button attributes in 79 may change generated inspect names. Use a fresh sheet for layout feedback.

The shared Edit and Run plot displays XYZ ranges of sampled work points in display units. It includes rapids and the rough reader's initial origin, excludes the live tool marker and clears numbers on edit or unavailable preview. Unsupported blocks show an incomplete preview warning. Curves can extend beyond the sampled points. The display cannot establish clearance, travel limits or interpreter approval.

## Proposal 79 for Claude

[913a49b](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/913a49bb458a7985e118e2aebb30c648882f5a89) follows 78. Fetch codex/manual-controls-79 and apply with `git cherry-pick -x 913a49b`. The [Manual review](manual-states.md) covers the distinction between MDI and spindle eligibility. Send and FWD now reflect the existing guards. Return preserves blocked drafts and explains refusal. Stop remains accessible. No backend policy change.

## Proposal 78 for Claude

[cfecd5e](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/cfecd5e92f4ec0476e9266064c700bc672fa4afe) follows 77. Fetch codex/window-recovery and apply with `git cherry-pick -x cfecd5e` after 77. Test files only. Run from the GUI checkout with Qt and pytest-qt installed.

~~~sh
MILL_SIM_WINDOW_RECOVERY=1 QT_QPA_PLATFORM=offscreen bash tools/run_sim_tests.sh -s -k test_sim_window_recovery
~~~

This module uses a separate isolated SIM session to avoid competing with the integration suite for the GUI HAL component. It delays one status poll, restores normal polling, injects a status exception, then closes and recreates the client against the same SIM. Require a pass and all 25 pins bound before and after restart. See [display evidence](software-interface.md#full-window-status-recovery).

## Proposal 77 for Claude

[3dfcf5c](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/3dfcf5cb4e5d84f381abaa855feec9f8b6eeb7e1) on 96fcca6 adds optional SIM test 46. Apply with `git cherry-pick -x 3dfcf5c` after fetching codex/retained-cam-sim. No runtime changes.

Run separately in a fresh, isolated LinuxCNC SIM environment from the GUI checkout. Set MAIN to a trusted absolute main checkout containing the [reviewed LF files](cam/freecad/reconciled/README.md).

~~~sh
MILL_SIM_CAM_DIR="${MAIN:?}/docs/cam/freecad/reconciled" tools/run_sim_tests.sh -s -k test_46_retained_cam_snapshot_checks
~~~

The test verifies the four SHA-256 digests before setup, homes SIM, sets G54 at (3, 3, -2) inches and installs virtual tools T1 and T2 with one-inch length offsets. It checks the selected path and exact bytes around each interpreter and subset check. Save the four printed results, GUI revision and SIM version. No cycle Start is sent. Tool prompts and active-cycle replacement still need separate observation. Omit the variable to skip this case.

## Adopted proposals 68–76

[Claude adopted the complete queue](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/96fcca6/agent-sync/claude-gui.md). The following entries are historical review notes. Skip all cherry-pick instructions for this revision.

[68 — shared switch diagnostics](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/aef395df248cf4acae82f0b71ea0b1a15bff5a85) applies to 6cf42d6. Use `git cherry-pick -x aef395df248cf4acae82f0b71ea0b1a15bff5a85 4ca956f313b34a52add0d724848a32d884365e01` after fetching codex/f06-switch-diagnostics. The 60 focused Windows tests used a fake controller. In SIM compare I01/I03/I05 against each joint's positive limit flag, verify I00/I02/I04 and I06–08 show as absent, then disconnect and verify the readings clear. The flag reports controller status only. Apply both commits together.

[69 — mock switch state](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/4ca956f313b34a52add0d724848a32d884365e01) fixes the false clear reading in 68 after an offline trip. All three axis cases failed before the correction. All 12 focused diagnostics and limit tests passed after it. Injected trips and releases now follow the same snapshot as Manual.

[70 — desktop launch mode](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/74b8c6b2dbd935bce8168b4ce2169b1e68a5c817) follows 69. Fetch codex/desktop-mode-check and cherry-pick 74b8c6b with -x. The desktop entry point rejects both spellings of Live mode after parsing, including with no standard error stream. The ordinary Linux source entry point keeps its existing confirmation rule. Fifteen parser checks passed. The fresh Windows bundle rendered the offline demo at 1920 × 1080.

[71 — recheck replacement after AUTO](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/bfc8eda8d129c98b0b274dfadbc53339695f7202) follows 70 on codex/active-load-recheck. See [P8.6](cam/README.md#p86-active-program-protection). In SIM confirm idle loading from Manual, active load rejection, then loading after the queue drains. Check whether the first status poll after acknowledgment reflects AUTO. If stale or unconfirmed, retry manually after the status refreshes.

[72 — Save log](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/94c423361b03699f45e0c31cacb3ea3a458d2b00) follows 71 on codex/diagnostic-log-export. Before a planned restart, open Diagnostics and select Save log. Each click saves a new JSON file under `~/Industry Mill Logs`. Keep paths and command data private. Check missing_rows before relying on the sequence. The file records mode at export and local clock times for displayed rows. No automatic recovery after an unexpected exit. Export is synchronous, so use it at rest. The Windows preview through 70 predates this button.

[73 — editor layout](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/ceef51973c65e083c54ab1364e6442062ab33cb8) follows 72 on codex/editor-layout. Drag the divider on Edit to store the relative width in the per-user Industry Mill 3040 Layout INI. The only key is editorPercent. Values outside 20–80 or unreadable numbers fall back to 52. Two separate Windows mock editor processes used an isolated settings directory. The first closed with 1000/646 pixels and metric selected. The second opened at 1004/642 pixels in inches with an empty editor and no loaded gate. Neither issued a backend command. This tests a normal editor restart only.

[74 — recovery after a failed display refresh](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/1339cd1be209daf8dad4fce1ccfd017a5255dece) follows 73 on codex/display-refresh-recovery. An exception while applying a snapshot leaves a warning, disables the tabs, discards pending resume confirmation and suppresses GUI Start dispatch. The machine may still be running. Request Abort sends an explicit backend request. Acknowledgment requires a further successful fresh refresh and establishes a new Start counter baseline. Verify actual controller state separately. A frozen process, a failed screen and independent panel or controller actions are outside this recovery path.

[75 — offline operator home](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/6881a1f5aa3c5864bb4e8fb302a823db2935d279) follows 74 on codex/survey-offline-home. The offline launcher now simulates final home at X15.5 Y11.5 Z0 inches. These are SIM placeholders. Direct MockBackend fixtures retain the zero datum for historical CAM and motion comparisons. Use create_backend("offline") for operator walkthroughs. No switch search, polarity or physical trip point is simulated. The offline screenshot demo uses X13 Y9 Z-1 as its synthetic work datum and checks arrival before touch-off.

[76 — read-only F09 pairs](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/dd9144047d8797d9c58eca74b04f1fda763a61f5) follows 75 on codex/scale-interval-log. Adds a LIVE-only survey button in Diagnostics using existing status samples. [Worksheet import](hardware/linear-scales.md#f09-count-worksheet) uses the local Save log export. Verify with fake readings only pending hardware review.

## One checkout for Linux SIM review

[Claude adopted proposals 52–67](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/6cf42d6/agent-sync/claude-gui.md) on top of M1. Use 96fcca6 with 68–76 for new work. The old combined branch and Windows preview through 64 predate the single positive switch model. The adopted operator mock now homes at the positive ends. Keep the LIVE candidate disabled.

On an isolated SIM host, from a fresh parent directory, use the adopted source with the following commands. Run only changed areas between milestones.

```bash
git clone --single-branch --branch claude/mill-gui-foundation https://github.com/jacob-cnc/Mach3-to-LinuxCNC.git mill-review-62
cd mill-review-62
git switch --detach 96fcca64b711923154980fdb07061ea9063f57b7
tools/setup_mill_venv.sh --test
```

The directory name preserves existing CAM helper examples. The [feedback monitor trial](hardware/linear-scales.md#isolated-hal-trial) remains separate from the controller SIM.

## Windows operator preview

Use the archive of 6881a1f from codex/survey-offline-home for the preview through 75. Verify it from main at 23519a0 with the queue ending at 75 with `python tools/replay_gui.py --verify-copy PATH` before building. Run these commands in the extracted GUI directory after verifying the copy. This uses the existing desktop spec without replacing installed shortcuts. Keep the entire output folder together.

```powershell
py -3.11 -m venv .venv-build
& .venv-build/Scripts/python.exe -m pip install -r packaging/requirements-windows.txt
& .venv-build/Scripts/python.exe -m PyInstaller --workpath build/review-75 packaging/industry_mill.spec
& '.\dist\Industry Mill 3040\Industry Mill 3040.exe' --mode offline
```

Use a new work directory for every changed source tree. An incremental build reused the previous Help text in the executable after a source change. Verify the packaged Help via F1 by searching for “Cycle Start and Pause”. The topic should locate the simulated buttons on the Manual tab.

Use Offline for the Windows walkthrough. Check the Manual, Run and Diagnostics views with mock data. The desktop bundle excludes LinuxCNC and HAL. A visible DRO here gives no evidence about physical encoder direction, resolution or loop stability.

## Offline Qt failure capture

Claude reported one abrupt Qt termination on Linux in five offline runs of 1e691aa. To preserve the last pytest phase, use the trusted offline GUI environment and a new private directory outside the GUI checkout. Record the exact GUI and main revisions alongside the evidence. Run from main.

~~~sh
python -B tools/trace_offline.py GUI_ROOT PRIVATE/new-run --independent
python -B tools/check_offline_trace.py PRIVATE/new-run EXPECTED_COUNT --independent
~~~

The first command collects ordered IDs in a separate Python process before executing any tests. Collection imports the trusted test modules. If it fails, inspect `collection.log` and use a new directory for the next attempt. Keep `independent.json`, `phases.jsonl`, `exit.json` and both logs together. The second command requires both ordered lists to match every completed test. A trace marked independent always requires its separate list, even without the checker flag. A focused `-k` investigation must omit this option.

Both processes use the same three offline directories and pytest configuration. Review which tests were expected at that revision separately. Matching lists cannot detect an exclusion common to both processes.

Replace EXPECTED_COUNT with the independently established offline count for the exact revision. For example, the Windows run through proposal 37 had 943 tests. Investigate count changes against the test diff. The checker requires an unfiltered serial run with passing setup, call and teardown for each unique test, a final successful pytest return and a clean process exit. New journals also record the collected test IDs in order. Older journals report a weaker count and phase check. A skipped test, partial journal or filtered reproduction cannot support a full pass. Review collection configuration separately since an omitted suite could also be absent from the recorded list.

The runner launches the logic, backend and GUI suites in an isolated offscreen Python child with fault handling enabled. It clears inherited pytest command options. Add `-k EXPRESSION` for a narrower reproduction. Preserve `pytest.log`, `phases.jsonl` and `exit.json` together. Check the child exit code even if the journal reached return. A crash during interpreter shutdown may follow a successful pytest result. A last setup, call or teardown entry records where execution was observed, not necessarily which test caused the fault. The journal changes timing. Compare against an uninstrumented control. Keep logs private and redact paths or job details before sharing.

A synthetic child exited abruptly with code 73 during a test call. The parent recorded 73 and the journal retained the test name and phase. Three targeted Qt cases on df22c0e3 completed normally. These checks validate capture only.

On Windows the traced run on adopted 1e691aa passed 912 tests in 556.92 seconds. All 912 test IDs recorded passing setup, call and teardown results. Pytest returned zero and the child process exited zero. All 461 files matched the original Git archive afterward. This run did not reproduce the Linux failure.

## Proposals 52 through 67 adopted on 414f96d

[Proposal 67](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/625abcde828403f2e44f4cf559c5450f5b38ab5f) follows 66. LIVE Diagnostics shows the controller speed and direction request separately from O00. See [P7 interpretation](spindle-review.md#command-versus-evidence).

[Proposal 66](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/74e3066beed37725c80501d0512f3eecd1516a80) follows 65. O00 displays the gated command and marks a blocked request. No measured rotation is inferred. E05B reserves CW and CCW without connecting either to a VFD direction input.

[Proposal 65](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/064faea5ad5e7ffb97de5cf64e675e05ce40dff2) follows 64. The prior LIVE draft used absolute speed and a direction-independent run request. The new draft uses [LinuxCNC direction pins](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/emc/motion/motion.c#L651-L652) and valid, fault-free I14 data. An active unsupported request drops the chain feeding the restart latch. Both PWM enable and O00 depend on that latch. The qualification signal has no writer, leaving spindle runs inhibited. No RPM feedback, independent cooling protection or physical direction verification is provided. Both pumps stay manual. The SIM reset trial omits this board-specific gate.

[Proposal 64](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/ead7e704787bd59a0f4929e3b1dc923c5a74627f) follows 63. Help now locates the simulated Cycle Start and Cycle Pause buttons on the offline Manual tab.

[Proposal 63](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/1af203f4e174526e892953782fde9e8a07534cf7) updates Help only. After the combined 62 checkout, apply 1af203f separately for corrected reset and MDI guidance, absent-panel limits and raw scale counts. The archived 62 baseline remains unchanged.

[Proposal 62](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/4b17033ac9bc4614a99bd78191cf3b9726c32ad8) follows 61. SIM mirrors the latch and request interlock with its existing simulated contact. The [2.9.6 io task](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/emc/iotask/ioControl.cc#L1086-L1140) raises the reset request on ESTOP_OFF and clears it after sleeping for the IO cycle. Check the actual controller handshake in the normal ordered SIM suite. Test 12 now requires ESTOP after contact restoration, OFF with no amplifier requests after reset and ON with a request only after Machine On. SIM still uses position loopback and cannot verify Mesa feedback.

[Proposal 61](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/ea7c6d003abb21fe2ad909816234b1fe85853438) follows 60. Require a fresh reset after an observed stop with all axis requests clear. See the [isolated HAL trial](hardware/linear-scales.md#isolated-hal-trial). Confirm actual iocontrol reset pulse timing and a separate Machine On action in simulation before considering adoption.

[Proposal 60](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/870630078ab9022619b3ce6e1276276942e26f34) follows 59. Each permit gate reads the full estop-chain result before its PID executes. Check loss of I09 and user enable with an outstanding amplifier request in isolated simulation. Keep the independent hardware stop and missing feedback qualification as release blockers.

[Proposal 59](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/02be471406a2675a7c82f848dd49130dadfa08b3) follows 58. With no handwheels, limit recovery cannot use the wheel instructions. An active switch or retained override now blocks the override request, homing, Machine On and the common motion gate in this profile. The Manual tab directs the operator to stop for review. The fake LIVE case reproduced an enabled override before the change. All 28 focused tests passed afterward, including the original mock recovery path. See P5.3 before any physical release.

[Proposal 58](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/59b1b754d745bed634f2c4124677795cd7a08668) distinguishes the [absent 7I73 profile](hardware/panel-bom.md#initial-profile-and-panel-transition) from a broken selector. Forty focused checks passed offline. Fake LIVE showed a pressed cabinet Pause, fixed feed at 100%, rapid request at 25%, no wheel counts and disabled wheel-mode controls. Native Smart Serial enumeration remains unverified.

[Proposal 57](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/6440b138dad88568ab0dec277a613c578ea5de2a) adds four read-only LIVE inputs for XYZ scale counts and mesa-link-trip. SIM retains its 25 pins. A fake LIVE profile and offscreen Qt showed 0, -1234 and 5678, a missing Y channel and all three readings suppressed on link trip. All 37 focused checks passed. See [F09](hardware/linear-scales.md#f09-count-worksheet).

[Proposal 56](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/cd35350922cd3d53165b0f29b88abf1c67158656) checks both the last snapshot and current I09 and I14 pins before Machine On. Four fake-binding cases previously sent the request after an input went stale or faulted between polls. All 24 focused tests passed after the change. Machine Off remained available. Offscreen Qt showed both rows changing from ok to stale when the validity bits cleared. The health values are unknown internally. This GUI check cannot guarantee atomic controller state or replace independent protection.

[Proposal 55](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/4cbd1c0667098b544976f559ecded3df60f057ec) follows 54. The draft now invalidates I09 and I14 on any sampled [packet error or error-limit indication](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/hal/drivers/mesa-hostmot2/hm2_eth.c#L871-L897) or [watchdog bite](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/hal/drivers/mesa-hostmot2/watchdog.c#L140-L145). The [io_error parameter](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/hal/drivers/mesa-hostmot2/hostmot2.c#L1437-L1447) cannot drive a HAL net. A self-fed OR holds the trip until teardown. Even a single reported packet error blocks automatic return. Review nuisance trips, independent stopping, Z retention and deliberate recovery before release.

Offline evaluation of the scheduled logic with other conditions true showed both valid flags, software enable and three axis permits clearing and staying low after each fault cleared. The fake board registered 78 names. Repeat on an isolated SIM host. Check the GUI shows unknown status, record the trip before teardown and require fresh position qualification. A frozen thread, missing initial data, an unreported error or an unwired contact may escape these indicators. No physical stopping behavior is established.

[Proposal 54](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/1cdd1d88002cdb36b9af20511e9718cad34ad533) follows 53. The [2.9.6 Ethernet driver](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/hal/drivers/mesa-hostmot2/hm2_eth.c#L1288-L1291) copies four characters for 7I95T and lowercases I. The [instance formatter](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/hal/drivers/mesa-hostmot2/hm2_eth.c#L1487) gives hm2_7i95.0 for the first board. The previous fake component reproduced the incorrect T suffix. All 75 distinct suffixes in the candidate matched driver format strings. The fake DPLL timer uses float and stepgen timer selection and PWM output type use signed integers. Confirm actual installed names, firmware and enabled channels separately.

[Proposal 53](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/509a5a15328eb06b4ed1759c681098d9b095256a) integrates [XYZ scale feedback](hardware/linear-scales.md) into the LIVE draft. It can be picked independently. The driver placeholder explicitly prevents hardware startup. The smoke harness supplies dummy numbers only in the temporary fake-board profile. Native load is pending.

Claude adopted 44 through 51. All eight intermediate trees matched the queue at 42c960e. Claude reports 1,098 offline passes and deferred SIM. Only the handoff changed after b8a4090.

[Claude adopted 38 through 43](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/5fb0848/agent-sync/claude-gui.md). All six cherry-pick source IDs and intermediate trees matched the queue at c942b63. The handoff alone changed after 443ed57. Claude reported 1,026 offline and 60 LinuxCNC SIM passes through 43.

[Proposal 47](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c920bea7dffc8e3d4e42b555968661936d1e1799) tests P8.6 with actual mock cycle transitions. Run tests/gui/test_active_revision.py offscreen. During running, paused and single-block wait, an external edit blocks Save, a draft can be saved separately and previewed, and Load cannot replace the staged job. The original finishes at Y1 inch. A second disk edit requires Reload and explicit Load before the revised job finishes at Y0.5 inch. Original staged bytes survive both runs. The queue through 47 passed 55 focused offline tests in 38.16 seconds across the active revision, editor revision, edit check, absent setup, block units and resume arc modules.

[Proposal 48](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/eccc63be8e7d512074b3ae801b6ed883fe049b57) adds P8.5 log detail. Select a Diagnostics row to read and copy the complete request, arguments and result or controller message. Later messages leave the selection readable. The banner treats angle brackets as literal text. The isolated patch passed 40 tests. Combined 8dd1629b passed 45 including poll failures, long messages, command rejection and screen fit. Both normal and abrupt runs of tools/check_window_restart.py passed. The new display starts in inches with no command history or approval. Staged bytes survived. The mock limit was injected again. These tests do not verify LinuxCNC reattachment or persistent user preferences.

The full Windows suite through 48 passed 1,073 offline tests in 611.21 seconds with clean exit. Both ordered collections matched the journal and all 477 files matched the original queue at d396a60 after execution.

[Proposal 49](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/a01e9ebc5aa80fdf35ddbe019b14f77b8442a9fd) addresses conflicting unit declarations. Previously the editor labeled `G20 G21` as inches, the mock took the last word and the subset accepted it. The preview reader, initial unit indicator, subset and shared mock and restart screen now check for repeated or conflicting units and fractional lookalikes. This preserves the existing restriction on unit changes after motion in the SIM subset.

The isolated build passed 655 tests. Combined c3bb606f passed 748 focused tests, 28 CAM scans, tools/check_display_units.py and tools/check_run_units.py with --circles. Separate fresh mock Start requests refused G20 G21, G21 G21 and G21.01 on line one with unchanged axis snapshots. Native interpreter and machine evidence remain separate.

[Proposal 50](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/4ddaa70a87e1153f1efe2899590c67f93698cb8f) defers mock MDI work system and length changes until the block passes validation. Previously a rejected G55 block could leave G55 active and change compensation. All five refusal cases in tests/gui/test_mdi_frame.py failed on 5fb0848. All seven cases passed with the isolated patch. Valid G20 and G21 entries in opposite display modes each sent the original literal once, reached machine X1.5 and work X1, and preserved unspecified machine axes. The combined tree 7a340715 passed 710 focused offline tests including logic, backend, manual setup and guided restart. This change affects the mock only.

The Windows offline suite through 50 passed 1,092 tests in 629.26 seconds with clean exit. Both ordered collections matched the execution journal. All 479 extracted files matched the queue at a406da5 after testing.

[Proposal 51](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/56cb332dd6cef8dd5b38278b52b9e126733bae69) addresses the [AUTO read-ahead finding](operator-workflow.md#lathe-comparison). In AUTO the display and automatic return to Manual now require interpreter idle, an empty queue and in-position feedback before treating an unpaused job as idle. Missing queue or position evidence keeps the job busy. Pause retains priority. All five queue cases failed before the patch. All 305 backend tests passed on the isolated proposal. Combined b77f97a9 passed 343 backend, cycle, program gate, poll failure and resume panel tests in 241.39 seconds. All 480 extracted files matched. Native SIM must still check final motion, a paused queue, fresh Start after completion and mode return timing.

[Proposal 52](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/d3b0eb9e32d94d1b9557df685f9399da1ab11676) schedules selector conversion before both scale lookups and the valid-position lookup in SIM. The three order warnings on b77f97a9 clear on b9b0c811. All 21 lookup entries and 221 net pins passed static checks. Motion scheduling is unchanged. In native SIM, trace selector input, converted code, both scales, validity, jog enable, counts and position across 4 to 5 and back, with a count before, during and after each change. Check both modes. Same-cycle response at motion remains unproven.

The full Windows suite through 51 passed 1,098 tests in 689.64 seconds with clean exit. Both ordered collections matched the journal. After testing all 480 file names and SHA-256 values matched b77f97a9 from the queue at 007703e. This includes fake controller checks only for the AUTO change.

## Earlier evidence

[Claude adopted proposals 1 through 29](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/3d4ec76/agent-sync/claude-gui.md). Each cherry-pick source and intermediate tree matches the [prior queue](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/7d3467c/agent-sync/gui-review.txt). Commit 1e691aa is the last code change and has tree 7469cf96. The subsequent 3d4ec76 changes only the handoff. Claude reports 60 SIM passes on LinuxCNC 2.9.6 without acknowledgment timeouts and four Linux offline passes of 912 tests with ten skips. One other offline run terminated in Qt. Root cause remains open.

[Claude adopted 30 through 37](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/fc52c30/agent-sync/claude-gui.md) through 5ca9833. All eight source IDs matched the [previous queue](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/41784de/agent-sync/gui-review.txt). Each intermediate tree differed only in Claude's handoff. Claude reports three clean 943-test Linux offline runs and 60 existing LinuxCNC 2.9.6 SIM passes in 919 seconds. Dedicated native tool readback, M6 effects and guided ordering checks are still assigned to Claude.

The [current queue](../agent-sync/gui-review.txt) pins 6cf42d6 with no outstanding proposals. The earlier pair through 39 was tested separately. Replay matched 468 files on 10aef681. Only the handoff differs from 57d9dcef. The refreshed build passed 611 focused Windows offline tests in 53.74 seconds, 28 CAM scans and the fault, single-block and restart rehearsal in both units. Native checks remain open. Earlier pending counts below describe historical trials.

[Proposal 40](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/6b5abe284741d8fffde490c70db2f6d3c50b0702) invalidates simulated jog counts when stale data or a mandatory status fault clears between polls. Four counts on X at position 2 moved the unpatched mock 0.004 inch in incremental mode and 0.008 inch in velocity mode. Twelve cases failed before the patch. All 600 standalone backend and logic tests passed afterward. Replay through 40 matched 469 files on 60fe310b and passed 647 focused Windows tests plus 28 CAM scans. This change touches only the mock and its tests.

The full Windows offline run through 40 passed 988 tests in 566.55 seconds with clean exit. Setup, call and teardown passed in the exact order of both the recorded collection and an independent collection. Post-run replay against the [queue at d8089ef](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/d8089ef/agent-sync/gui-review.txt) matched all 469 file names and digests on 60fe310b. This excludes proposal 41.

[Proposal 41](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/940a441706158da7362fc9ca08673758c1af4a46) clears elapsed time when status becomes unavailable. A display that misses the end of a job cannot infer its duration from the reconnect timestamp. The timer stays unavailable until a fresh inactive-to-active transition. This also clears any previous duration on loss of status. The change affects the Run tab only. Four controlled clock cases failed on fc52c30, then all 13 standalone timer and Run tests passed. Combined tree 313acd04 matched 470 files and passed 660 focused Windows tests and 28 CAM scans.

Run `python -B tools/check_link_recovery.py TRUSTED_GUI_ROOT --elapsed` in the offline GUI environment. The new full-window cases inject stale data and disconnection separately, recovering during the next block or after program end. They check the listing and preview highlights, command lockouts, staged bytes, current line, RPM command and absence of additional backend requests. All four elapsed cases failed on fc52c30 and passed on 313acd04. Omit the flag to check the published branch without the timer change. Continued mock motion during lost display status is a test condition only. Native behavior remains open.

The full Windows suite through 41 passed 992 tests in 579.22 seconds with a clean process exit. All phases passed in the same order as both the embedded and independently collected lists. Replaying the queue from 0c754ec after the run matched all 470 files on 313acd04. This excludes the two subsequent arc proposals.

[Proposal 42](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/8abdf43bdf6648756b657a2249ade890361a24f6) retains center-only G17 circles and modal repeats in the mock and preview. It recognizes incremental arc centers (G91.1) and adds swept quadrant points to the chord mesh. Twelve initial regression cases failed on fc52c30. The final suite also covers short sweeps and signed zero at the negative X axis. All 580 standalone backend and logic tests passed. Combined 30ea7b4e matched 471 files and passed 676 focused tests, 28 CAM scans and the [circle plot rehearsal](program-handoff.md#offline-circle-preview). Native interpretation remains separate.

[Proposal 43](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/cc22112bc61f3366abc6a6b7a338a543a12b5be7) follows 42. The subset scan and preview reader now check arc center words and G80 cancellation. Nine initial cases failed on 42. The final standalone suite passed 598 backend and logic tests. Combined tree c52e1ca9 matched 472 files and passed 694 focused tests, 28 CAM scans and the three window tests with --circles. These results cover Windows offline checks only.

The full Windows offline run through 43 passed 1,026 tests in 571.77 seconds with clean exit. Both ordered collections matched the journal. The post-run comparison against the queue at e7e4d7d matched all 472 files on c52e1ca9.

[Proposal 44](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/1430974e570edde7ad6e4be6350c3059cae0e5c9) removes standalone G2/G3 from the generated preamble. The plan identifies the first body line needing an inherited arc direction and inserts it there in the generated copy only. An explicit motion mode cancels the need for insertion. Coordinates and feed retain parsed precision without exponent notation. Two legacy assertions that expected standalone arc commands now check the replacement behavior. All 598 standalone backend and logic tests passed. Replay matched 473 files on a8794e2c. Combined checks passed 728 focused Windows tests and 28 CAM scans. See the [48 retained resume cases](cam/freecad/reconciled/README.md#guided-resume-after-arcs). Native guided resume verification is pending.

The Windows offline run through 44 passed 1,060 tests in 572.63 seconds with clean exit. The journal matched both ordered collections. All 473 files matched tree a8794e2c against the queue at 71f5123 after testing.

[Proposal 45](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f4ae2ec033678db890ff66e932c83cc409f9011b) resolves units before converting mock and preview lengths. Previously `G1 X25.4 F254 G21` produced 25.4 inches at 254 in/min. It now produces one inch at 10 in/min. Six regressions compare both unit transitions on lines and arcs, including center offsets and the next block. Standalone logic and backend passed 570 tests. Combined tree 91235220 passed 734 focused tests in 71.01 seconds and 28 CAM scans. No native behavior changed.

The Windows offline suite through 45 passed 1,066 tests in 582.96 seconds with clean exit. Both ordered collections matched the journal. Post-test replay against 67b7f63 matched all 474 files on 91235220.

[Proposal 46](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/3230fc9b1bfe3f46d4abdff99ec1121cef2103bb) adds offline P8.7 GUI tests with both sensors absent. In inch and metric displays the operator saves T2, confirms T1, activates G55, touches off XYZ and confirms T2. Probe and setter controls stay disabled at the final check. Machine coordinates and the work offset table remain fixed across the second change while work Z rises 0.375 inch. Run `python -m pytest tests/gui/test_absent_setup.py tests/backend/test_manual_setup.py tests/gui/test_tools_offsets_tabs.py` offscreen. All 16 passed on fc52c30 plus this test and on combined 5c801961. Native SIM and hardware remain open.

The six-patch build through 35 passed all 939 Windows offline tests in 550.17 seconds. Post-run replay of the queue at 727b9c9 reproduced df22c0e3 and matched all 464 extracted files.

[Proposal 36](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/ea1a116) applies directly to 1e691aa. Closing the main window previously left the editor timer active and the loaded-program check pending. Both cases failed on the adopted build and passed on the isolated patch. Close now stops the timer, detaches the result callback, invalidates prior passes and cancels queued interpreter work. Already running checks can finish without updating the closed display. Window close does not wait for them. Python process exit can still wait for worker completion.

The traced Windows suite through 36 passed 941 tests in 580.66 seconds. All 941 IDs had passing setup, call and teardown results. Pytest and the child process returned zero. Post-run replay matched 465 files on d98ded91. These are independent shutdown findings. They do not identify the cause of the intermittent Linux Qt termination.

[Proposal 37](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f21125a) follows 36. Closing the display invalidates guided resume review before backend shutdown. Previously a late confirmation armed a resume in the mock, and a planning dialog could still progress to confirmation. Both new tests failed on 36 and passed on 37. The tests require unchanged command history, no armed plan and the same loaded snapshot. This covers pending review only. Closing the display is never a command to stop an active job.

Replay through 37 matched 466 files on c85f8c05. The combined tree passed 42 focused offscreen shutdown and resume tests in 74.76 seconds. A subsequent full Windows offline trace through 37 passed 943 tests in 565.38 seconds. All 943 test IDs had passing setup, call and teardown records, with a clean process exit and 466 matching files after the run. Native display shutdown and recovery remain open.

[Proposal 38](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/219e56d9fb93943e90aa3f5c6a1b06d0efb204cf) stops the simulated spindle on M6, including reselection. When confirmation is required, the mock defers compensation, manual coolant prompts and remaining block actions until confirmation. Abort discards them. Six regressions reproduced before the change. All 548 standalone backend and logic tests passed afterward. Combined tree 7c3fbc5b matched 467 files and passed 608 focused Windows offline tests and 28 CAM subset scans. Native behavior remains unverified.

[Proposal 39](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/87b8c1e947ed0293efdf5ca9227c83b61eab99c9) follows 38. Zero feed and soft-limit faults left the idle mock displaying 500 RPM. A missing tool left the manual flood prompt active. The mock now clears spindle direction, motion and both manual prompts while preserving the fault reason. Three cases failed before the fix. Afterward 551 standalone tests passed. Combined tree 57d9dcef matched 468 files and passed 611 focused Windows offline tests plus 28 CAM scans. No live backend changes.

The full Windows offline run through 39 passed 952 tests in 589.52 seconds. The journal had successful setup, call and teardown for every test and a clean process exit. A separate collection matched the exact order and contained all 912 published test IDs plus 40 new ones. All 468 file names and SHA-256 values matched after testing. The [panel command log](software-interface.md#offline-panel-command-log) covers an additional held Start and reconnect rehearsal.

Proposal 30 [d9bc53d](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/d9bc53d) applies directly to d69de5b. The program subset scanner tracks tool selection separately from the modeled spindle. A pending selection cannot authorize G43 for a different tool. A generated restart may still reapply compensation for its reported spindle tool. Repeated, fractional or negative T and H words are rejected. This check cannot prove a physical tool change.

Ten new cases failed on the base. The isolated patch passed 265 logic tests. Combined replay matched 461 files on 47c2e7c1558a31a32aca5a349561efac0df611e3 and all 28 CAM subset scans passed. In native SIM, check refusal before a tool change and after unload, plus a successful split selection and change and a restart with the tool already loaded.

The 30-proposal tree also passed 585 offline tests across logic, backend, program gate, resume dialog, resume subset and panel Start in 213.77 seconds.

Proposal 31 [5f148ca](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/5f148ca) applies directly to d69de5b. Guided resume now follows [LinuxCNC execution order](https://linuxcnc.org/docs/2.9/html/gcode/overview.html) for a tool selection and change in the same block. If the skipped lines selected a different tool for a later change, the preamble restores that selection after setting compensation for the loaded tool. The confirmation shows the pending selection. A missing nonzero pending tool blocks the plan.

Four cases failed on the base. The isolated patch passed 259 logic tests. Replay matched all 462 files on 6033d86dc86986120ba3fd621f6ce366e5d7121e. Six plans combining either initial spindle with three word order and spacing variants passed the subset check and preserved the first resumed source line. For native SIM, compare the reported selection and spindle separately across the resume boundary, then verify the subsequent tool prompt. No physical change is established.

The full Windows offline run on proposal 31 combined passed 926 tests in 541.39 seconds. Post-run replay of the queue at ed6babc matched all 31 checkpoints and 462 files. Later proposals are excluded.

Proposal 32 [9d4a0fc](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/9d4a0fc) follows 31. The [LinuxCNC M6 contract](https://linuxcnc.org/docs/2.9/html/gcode/m-code.html) leaves length compensation unchanged and stops the spindle in the reviewed profile. Guided resume must not substitute a new register for an old one or carry an earlier spindle start through the change. A new spindle command on the change block still applies. Revisit this behavior for profiles with different tool-change rules.

Six cases failed on 31. Two positive controls passed before and after the patch. All 267 isolated logic tests passed. Combined replay matched 463 files on e5c1e0bed2dc9855e6398ef01405c76a4729022e. The inherited compensation input is still a boolean. This patch detects a change of modeled tool, without independently identifying the active register on entry. Native SIM should compare the planner with reported spindle and compensation state before and after the change.

Apply [proposal 33](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b02ff40) with 32 and 915d2c6. This test-only change expects the independent planner refusal for H2 with T1 while retaining all GUI refusal checks. The old test expected the planner to accept the mismatch before the original-source check rejected it. That expectation caused the only failure among 581 focused cases on 32.

Tree a89217bd matched 463 files and passed all 581 logic, backend and focused resume tests in 49.42 seconds. The GUI selection covered resume dialog, Run resume, frame refusal and original subset tests. The 28 CAM subset scans passed. This excludes native SIM.

[Proposal 34](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c5ddf1f) follows 29. The standalone check reconstructs active compensation from the spindle tool's table entry. Block Check and fresh SIM Start for nonfinite active Z length or a nonzero length without a unique matching table entry. The comparison uses the Tools display tolerance of 1e-9 inch and the existing inactive threshold of 1e-12 inch. Require another Check after disagreement. This cannot distinguish a zero-length active register from compensation off, or prove physical tool identity.

Both focused tests failed before the patch and passed afterward. Replay matched all 463 files on 119f24d7. All 28 CAM subset scans passed. Verify readback disagreement and recovery in native SIM before acceptance.

The combined proposal 34 tree passed 587 Windows logic, backend and program gate tests in 228.70 seconds.

[Proposal 35](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/7844c79) follows 34. Guided resume checks the same tool source and active length before preparing a confirmation in enforced profiles. A source warning, nonzero length with an empty spindle or unavailable length previously reached the dialog. All three tests now verify refusal, preserved loaded identity, no new commands and successful return to review after recovery.

All 35 proposals replayed to df22c0e37966f3b1dcc375c7944e0aafa026f21e with 464 files. The combined tree passed 36 focused GUI tests in 43.71 seconds and 28 CAM subset scans. These checks use synthetic readback. Native review should confirm the refusal message and require a new operator request after reconciliation.

On Windows with the fresh recovery environment, all 912 tests in tests/logic, tests/backend and tests/gui passed in 541.99 seconds on 7469cf96. Post-test replay matched all 29 checkpoints and 461 files. Separate checks passed for seven diagnostics, normal and abrupt display restart, and tool persistence with acknowledgment and timeout for both comment and metric edits. These restarts use fresh mock processes. LinuxCNC reattachment remains open.

### Earlier offline evidence on 51a0c08

All 911 Windows offline tests in tests/logic, tests/backend and tests/gui passed in 513.38 seconds on the 29-proposal tree `5dc74c2fee1d61a491a2aeed7c2aec48e5297e05`. The queue at 84ff8ae ends with c9014af. Post-run replay verified all 29 intermediate trees and 460 extracted file names and SHA-256 digests. Native SIM and adoption remain separate.

Proposal 29 [c9014af](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c9014af) depends on proposal 24. A tool source warning blocks the loaded-program check and idle SIM Start even when setup file hashes are unchanged. A warning observed while the check is pending or approved invalidates it. After reconciliation, run Check again. This change does not stop an active program or release LIVE Start.

Four injected timing cases failed on 968cf9a and passed on combined 5dc74c2f. The remaining 17 program gate tests and two tool source tests passed separately on Windows. Native SIM should verify agreement after normal tool changes and reloads. The gate depends on the warning reported by the backend.

Proposal 28 [1bd827c](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/1bd827c) depends on 27. A configured tool table must be readable before an interpreter check. The checker compares the source tool and parameter bytes with the original inputs after the interpreter exits. A changed file or a parameter file appearing or disappearing invalidates the result. A new SIM session with no parameter file throughout remains supported. This comparison cannot detect edits after the final read or changes reverted between reads.

Six cases failed before the patch. Two controls passed on both versions. The isolated change passed 278 logic tests and combined 15b587aa passed 541 Windows logic and backend tests. Interpreter execution was simulated. Native verification remains open.

The earlier queue at 561493c through proposal 25 passed all 878 Windows offline tests in tests/logic, tests/backend and tests/gui in 482.76 seconds. Post-run replay matched all 25 intermediate trees and 457 files on 296acd70.

Proposal 27 [4bebcf9](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/4bebcf9) removes duplicate and invalid numeric records from display data. With proposal 26 a fake controller poll retained active G54 and complete G56 while withholding G55 with conflicting parameter 5241. For interpreter checks, every nonblank source line must have a unique integer key and one finite value. Invalid records report a line number before the subprocess starts. Nonfinite overrides are rejected. This does not require a parameter file at initial SIM startup or validate completeness of all interpreter parameters.

Fourteen regression cases failed on 51a0c08. The isolated patch passed 270 logic tests. Combined tree 355922e1 passed 549 Windows logic, backend and focused offset tests. Native review should include the SIM-generated file after synchronization and restart. Check for any valid native record formats excluded by the stricter reader.

Proposal 26 [1190c84](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/1190c84) depends on 89f3246. In the Offsets tab, an inactive system requires three finite XYZ parameters. A missing, empty or incomplete file can no longer supply apparent zero readings for those rows. The active system uses controller status. Unavailable rows show dashes and cannot be selected for editing. If the selected row becomes unavailable, the tab preserves its draft and refuses writes and activation. A changed row requires explicit reload before editing resumes. This is a GUI restriction. Other command paths are unchanged.

Five injected cases failed on 89f3246 and passed with the patch. Combined f74906bf passed 271 Windows tests across backend, selected offset widgets and file parsing. In isolated SIM compare initial and synchronized parameter files with active and inactive rows. An available file row can still lag controller changes.

The queue at main 6446811 through proposal 23 produced tree `3168e179b2b8dc0bd64974910b49f26e924adf98`. All 872 Windows offline tests in tests/logic, tests/backend and tests/gui passed in 487.01 seconds. Replay after pytest matched all 23 intermediate trees and 455 file names and SHA-256 digests.

Proposal 25 [cc7e341](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/cc7e341) refreshes the tool and parameter file cache when device, file identity, size, modification time or ctime changes. Missing files evict the previous entry. If metadata changes during reading or parsing, the current poll receives no file data and the next poll retries. An in-place rewrite preserving every checked field may escape detection. Tool saves still reread disk independently.

Four injected cases failed on 51a0c08. The isolated change passed 225 Windows backend tests. Combined tree 296acd70 passed 266 backend and selected Tools tests and all four process restart cases with the warning check enabled. This tests local temporary files with fake bindings. LinuxCNC SIM file behavior remains open.

Proposal 24 [968cf9a](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/968cf9a) warns when the controller and cached file disagree on tool numbers, Z or diameter, or when the file is unavailable. The first differing tool is identified above the table. Dimensions come from the controller and comments from disk. The warning describes the last available comparison. It relies on the existing file timestamp cache. The independent save-time check still rereads the file.

Set `MILL_CHECK_TOOL_WARNING=1` and run `python -B tools/check_tool_restart.py PATH_TO_TRUSTED_GUI` from main in the GUI test environment. The four Windows trials cover comment-only and metric dimension edits, each with acknowledgment and timeout. After the metric timeout, a fresh GUI with retained controller dimensions showed a warning and could not overwrite the file. A new session reading the saved dimensions cleared the warning. All four passed on 958170f0, along with 276 backend and selected Tools tests. Fake bindings only. No physical tool changes or native reloads were exercised.

Using the queue at main 7a31168, all 864 Windows offline tests in tests/logic, tests/backend and tests/gui passed in 483.12 seconds on tree `9718d7cfafd70dad94a3e9baeefea89386b5681c`. After pytest, replay confirmed all 20 intermediate trees and 451 extracted file names and SHA-256 digests. This run ends at proposal 20. See [P8.4](software-interface.md#p84-running-and-paused-display-units) for proposals 22 and 23.

Proposal 21 [e71f587](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/e71f587) compares the nine logical panel inputs and jog-enable with raw samples at SIM attachment, wheel movement, button press and release, override changes and open rapid selection. It reuses existing polls. The comparison checks internal agreement. Keep the independent HAL observations in the SIM tests.

The offline fixture challenged each input with an unbound flag, missing value and conflicting value. It also exercised codes 0 through 6 and a stale snapshot. On Windows 223 backend tests passed on the isolated change and 234 on combined tree 3261d408. The native integration module skipped in both runs. Run the existing tools/run_sim_tests.sh on the isolated LinuxCNC host to gather native evidence.

Proposal 20 [99c2f81](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/99c2f81) decodes panel state from the pin samples already collected for diagnostics. A changing fake input reproduced a 0% panel request and a 75% raw reading in one poll on 51a0c08. Tests now count one read per poll for nine panel inputs and jog-enable, including transient failures and recovery. Unbound values remain excluded. Different pins are still sampled sequentially.

Windows passed 223 backend tests on the isolated patch. Combined tree 9718d7cf passed 242 backend and focused widget tests, six independent diagnostics checks and the static shared-limit profile check. For native SIM review compare each logical reading with its raw value in the same snapshot while inputs change. Check recovery to a valid zero. This change does not detect a link removed after initialization or determine signal age.

Proposal 19 [f359759](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f359759) labels P03, P04 and P05 independently when OverrideChannel.stale is true. Three injected cases failed on 51a0c08. Thirteen focused tests passed on the isolated patch. The combined tree 32f8d651 passed 15 focused tests and six independent diagnostics checks. The tests include simultaneous snapshot and channel staleness, unavailable requests and recovery. Current backends leave the per-channel flag at its default. This covers rendering only and adds no detection or controller logic.

The 18 proposals through 8b18396 produced tree `cb70844b7e0e8660a57e37bff359599105b9f976`. All 859 Windows offline tests in tests/logic, tests/backend and tests/gui passed in 570.07 seconds. After pytest, replay_gui.py verified all 18 intermediate trees and 449 extracted file names and SHA-256 digests. The separate six-check diagnostics run also passed. Native SIM and review on Claude's branch remain open.

Claude adopted the first 25 changes on 8905d4e. Commit 51a0c08 has exactly the expected tree a75033f33849614998dae5b882f9883c834f44c5. The following f40797b adds only handoff and CAM evidence. The current queue starts at 51a0c08 with eighteen further patches. Earlier proposal counts below refer to the [original sequence](../agent-sync/gui-review-8905d4e.txt). The first eight pending patches reproduce the end of that sequence. The ninth adds opt-in test instrumentation and patches ten and eleven cover Tools recovery and confirmation. Patch twelve restores manual coolant requests. Patch thirteen changes the resume dialog default. Patch fourteen discards obsolete coordinates. Patch fifteen checks the original program before guided resume. Patch sixteen blocks panel Start during confirmation. Patch seventeen moves large reviews to a worker. Patch eighteen corrects [coordinated mock feed hold](hardware/axis-review.md#p63-coordinated-feed-hold).

Claude reports 751 offline passes and 10 skips on Linux. Native SIM remains unresolved. Two runs lost command acknowledgments after program checks and one passed all 59 tests. See [Claude's handoff](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/f40797b/agent-sync/claude-gui.md).

### Reproduce the combined changes

From a trusted full clone of main, fetch the review branches and run the replay from the repository root. The [queue](../agent-sync/gui-review.txt) pins the GUI base, every individual commit and the expected combined tree. The [previous queue](../agent-sync/gui-review-3bc1e62.txt) preserves the five checkpoints on 3bc1e62. Reproduce them with `python -B tools/replay_gui.py --queue agent-sync/gui-review-3bc1e62.txt`.

~~~sh
git fetch origin
python -B tools/replay_gui.py
~~~

The command uses a temporary Git index. It applies each single-commit diff in order, checks the exact tree after each pending patch and checks the final diff for whitespace errors. It writes Git objects without changing the checked-out files, staging area, branch or remote refs. Use a fresh directory outside the checkout for any extracted test copy. After successful replay, create a new archive with the following command in a directory where the output name is unused.

~~~sh
git -c core.autocrlf=false archive -o ../gui-review-m1.zip 192fa2a9118a6c94c3cfd1cd7767ead63d55f82d
~~~

This trial reconstructs the specified historical base. It cannot establish adoption on a newer GUI revision. A missing commit requires fetching the corresponding review branch and history. Investigate a mismatch before relying on the archive. Never merge the combined trial into main or use it as an approved controller package.

### Large resume review

[Review b1740bf](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b1740bf87df2d7f3d5ebd3cda27b58264971183b) is based on 915d2c6. Apply after both 915d2c6 and b8cc967 so panel Start is blocked during planning. At 8192 bytes and above, a cancellable worker scans captured source and prepares the plan. Qt continues polling and rechecks the selected line, setup identity and source bytes before confirmation. File reads and listing creation remain synchronous.

Run `python -B tools/check_resume_polling.py TRUSTED_GUI_ROOT` with the GUI test environment. The offscreen Windows mock added 50,000 moves and used a 20 ms timer during review. It observed one Start request, no dispatch, 91 updates in 2.906 seconds and a maximum observed gap of 47 ms. These timings exclude initial loading and do not establish a deadline guarantee. The worker branch passed 74 focused tests and the combined queue passed 104. Repeat with target hardware and native SIM before acceptance.

### Panel Start during resume confirmation

[Review b8cc967](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b8cc967393ad2be4289e95dc6f18dbfaaeaa3fd6) consumes a new idle Start counter observed while the confirmation is open, including when the setup has invalidated the pending confirmation. On 51a0c08 a simulated press started the original job before the dialog returned. Both tests reproduced this in the mock.

The isolated patch passed both cases. The combined tree passed 22 focused tests. The Qt dialog remained open during the press. The mock stayed idle through both cancellation and acceptance, holding the button past closure, and releasing it. Acceptance issued just the load. A fresh press then started the selected program. This covers GUI-observed requests only. Check native SIM with an already approved original file, including a press crossing the poll boundary at closure. Physical panel behavior is unverified.

### Original program review before resume

[Review 915d2c6](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/915d2c628076e9b64d5e9e7d82b7e85f8e4a46ea) applies the existing subset rules to the entire staged source before showing confirmation in enforced profiles. Only the generated file receives restart exceptions. Its separate interpreter and subset checks remain required. Offline mock policy stays unchanged.

With a mock presenting the SIM profile, the original build reached confirmation despite a mismatched G43 H2, a G4 dwell, a G55 selection followed by G54, or a G53 move in the omitted prefix. In each case the original failed the subset scan and the generated file passed it. The patch refused all four before loading and retained the valid-source confirmation path. The isolated patch passed 15 tests. All fifteen proposals together passed 79 focused tests including the fake interpreter check of the generated restart. These cases establish static acceptance behavior only.

The new scan runs synchronously. Under concurrent tests a synthetic 50,000-move scan took 1.025 seconds on Windows. Measure target responsiveness before adoption and assess moving validation off the GUI thread for large files. Keep the source digest and setup identity checks across any asynchronous operation.

### Resume coordinates after a setup change

[Review 81ad22f](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/81ad22fc7dd05dcc98cd9bbddf1bf90a6cb765b5) invalidates Z on every G43 or G49, including repeated calls where a length register could differ. A work system change discards XYZ. A unit change discards XYZ and feed. Absolute coordinates and a feed explicitly provided on the same block still count, regardless of word order. This conservative rule can refuse redundant compensation calls until Z is established again.

On 51a0c08 both the original source and the generated restart passed the subset scanner after G49 or a second tool with G43 H2, despite the planner retaining the previous Z. Nine new planner cases reproduced stale values. The other five cover explicit replacement values or unchanged setup. With the patch, the Run tab refused the G49 case before confirmation, kept the original loaded object and issued no command. All 63 focused offline resume tests passed on the fourteen-patch tree. The separate subset policy still excludes G55 and source unit changes after motion. These tests do not validate LinuxCNC execution or physical clearance.

### Guided resume confirmation

[Review 59936fc](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/59936fc45126c97870898abd5679fb93ece58ad8) makes Cancel the default action. On 51a0c08 the actual offscreen Qt dialog armed a plan on initial Enter or Return. A separate panel Start was still required. With the proposal, Enter, Return, Escape and Cancel preserve the loaded object and issue no command. Clicking Arm resume issues a single load. The test also compares every displayed summary label and the read-only preamble with the plan.

All five dialog tests passed on the isolated patch. On the thirteen-patch tree 5935e999, 48 focused tests passed across tests/gui/test_resume_dialog.py, test_run_resume.py, test_resume_source.py and both logic resume modules. Repeat focus and keyboard checks on the target desktop before operator acceptance.

### Guided resume and manual pumps

[Review 6f0ab70](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/6f0ab702f09d6c36db089c37a2b00e79a3ee67a6) tracks M7 and M8 independently through the selected line's prefix. The confirmation lists the requests. The preamble clears prior requests with M9 then restores each active request on its own line. Both pumps remain manual. This relies on the mill profile keeping both coolant outputs unbound.

Nine new planner cases failed on the original source. The patch passed 43 offline planner and GUI tests. With all twelve proposals applied, 60 tests passed including backend coolant and HAL lint coverage. Native SIM verification of the preamble remains open.

Run `python -B tools/check_resume_prompts.py TRUSTED_GUI_ROOT -v` from main with the GUI test dependencies. The offscreen window uses the GUI's standard resume test program, a mock backend and a simulated Start press. It compares an uninterrupted run with a restart at the same source line. Before arming, it sets the opposite requests and checks that arming leaves them unchanged. During the resumed line it checks the Run label, both request flags and the three spare diagnostics. It compares final XYZ positions and checks that the prompts clear at completion.

All five cases failed on f40797b and passed on c5f5cebc. The cases cover M7 followed by M8, the reverse order, each single request after cancellation and cancellation of both. In the last case the original build retained both prior requests at the restart line. The test accepts the confirmation programmatically. Dialog usability and physical pump operation are outside its scope.

### Shared limit model on 8905d4e

All 25 proposals applied unchanged. The individual commit bases below describe their original review context. On the extracted combined tree run `python -B tools/check_sim_contract.py PATH_TO_GUI --shared-limits` from main. The static audit checked 25 GUI declarations, 19 modules and 221 unique net pins. For each simulated axis it checked motor command and feedback endpoints, both comparator branches, the combined home and limit destinations, function order and Z-first sequence. It does not validate runtime timing, switch positions, physical polarity or live wiring. Use the [register evidence](hardware/io-register.md#axis-switch-evidence) for the distinction between switch count and independent signals.

### P4.8 display recovery

The six new cases in 1cd3f9f failed on 8905d4e before the display change and passed after it. Two inject unknown work probe and setter readings directly. Four exercise stale and disconnected snapshots with contacts clear or made. The Manual tab hides the limit recovery caption and labels all three axes unknown. Both device displays show unavailable until current readings return. The earlier 835ba24 provides the unknown contact representation from the backend and handles it in Diagnostics and Probing. Apply both changes for end-to-end coverage.

The 26-proposal tree f9312032 passed 26 focused offline cases across contact display, probe reads, limit switches, manual states, diagnostics and poll failure. This is display evidence only. No control logic or hardware binding changed in 1cd3f9f.

Run `python -B tools/check_link_recovery.py TRUSTED_GUI_ROOT` with the mock test environment. The full window polls a mock with a Y limit, an active work contact and a clear setter. The 26-proposal tree missed the stale lock caption and retained the disconnected warning on both fresh polls after recovery. The 27-proposal tree e05e8b84 passed the same sequence without issuing a command. The link warning clears before new Start feedback. It grants no permission to start.

Three caption regressions failed on 8905d4e and passed with f887e7d. The combined focused suite passed 58 tests with extended Windows temporary paths. With default paths 57 passed and the long-name layout fixture failed during directory creation. No controller or native SIM was involved.

### P8.5 attachment to an existing program

[Review b53a580](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b53a580bc0c73af5f4f92784b1b8c1f01b23e460) requires a program load in this session even if the editor reports declared units. Previously a fresh display with a visible G21 file blamed missing units when the editor had no load. A genuine missing units declaration on a loaded file retains its own refusal. The reserved selector test now supplies a matching editor path so it still reaches the selector check.

The patch passed 26 focused tests independently on 8905d4e and again in the combined tree. The added attachment case in `tools/check_link_recovery.py` failed on the 27-proposal tree and passed on the 28-proposal tree. It verifies the controller listing stays visible, Run From Line is unavailable, previous and disconnected Start counts produce no refusal, a new request explains the session requirement and the command log stays unchanged. These checks depend on the earlier counter and resume changes as well. They use a mock with a preloaded file. Native SIM reattachment remains open.

### P8.5 Run tab telemetry

[Review db5e2e8](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/db5e2e8f37f0b59de5e5c2e476626deff139f835) suppresses stale running, pause and step prompts, line highlighting, tool marker, elapsed time, feed, spindle command, overrides and coolant request. Both pumps remain manual. Single Block is disabled until fresh data returns. Abort remains available while connected. The listing remains available for reference.

All six injected stale and disconnected cases failed on 8905d4e. The patch passed 21 focused Run tests alone and 22 with the previous proposals, including display unit changes while unavailable. The expanded full-window link recovery check passed on 72f84cf0, including marker and resume chip visibility. These are mock results only. The Manual tab follow-up is below.

### P8.5 Manual tab telemetry

[Review b5d0ba2](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b5d0ba2a17689b5bfde271e5131c96cc416c3a86) builds on 1cd3f9f. Apply that earlier reading-status change first. Both stale and disconnected samples left the old program and line visible on the parent. The patch marks program, overrides and wheel values unavailable and clears mode selections and panel lamps. Single Block and both jog mode buttons are disabled until the link recovers. Unit toggles during the outage cannot bring back the old values. Both new cases passed and the 30-proposal tree passed 35 focused window and panel tests.

### P4.8 status ribbon history

[Review 33ee911](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/33ee91116d10764613739d57507f4cebb7d41e6b) distinguishes missing data from an actual received position. On 8905d4e the ribbon described default zeros as last received and showed LINK OK for a connected snapshot with missing freshness. The patch shows dashes before any fresh sample, then retains the most recent fresh XYZ values during outages. Work and machine coordinates and display units can still be switched while the values are dimmed. Power and program status read UNKNOWN. Tool and interpreter units are blanked. This changes display history only. Power command handling is unchanged.

All three injected snapshot sequences failed before the patch and passed after it. The combined tree passed 43 focused tests and both full-window recovery checks. Connected but missing data is a synthetic input for checking consistency with the backend command lock. No native controller behavior is inferred.

### P4.8 diagnostics before the first sample

[Review 88774d6](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/88774d68d2a0ffc5e174aad78d383d384f4b93b7) follows 5b00278. Connected snapshots marked MISSING now clear all diagnostic commands, readings and HAL rows. Previously the tab described these as last received, including default panel values. A STALE sample still shows labeled readings. Two injected cases failed before the patch and passed after it. Both use Python data objects, including the case labeled SIM.

The combined 32-proposal tree passed 23 focused tests. All three full-window recovery checks passed. The new case injects missing data from the first poll, changes display units, checks all diagnostic cells, command lock caption, Run feed and position readout, then restores fresh data and checks that no command was issued.

### P8.2 work offset changes during editing

[Review 89f3246](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/89f3246d358dd6a4e3d22decfc10550c0c2d2336) compares the selected XYZ row with the editor baseline at paint and dispatch. An external Y change from zero to -2 inches disappeared on the original mock when Set All submitted a draft X. The proposal blocks both single-axis and full-row writes on a changed row, keeps the draft and offers deliberate reload. Other systems remain independent. It blanks unavailable readouts and updates tool length and G92 immediately on display unit changes.

Eleven new cases passed on the patched base. The combined tree passed 22 focused tests, including one-time six-decimal G20 and G21 readback. This compares available snapshots only. Controller changes after the last sample or stale inactive-system parameter files can still escape detection. Verify native readback and external edits in disposable SIM before accepting.

### Intermittent SIM command acknowledgments

From main run `python -B tools/ack_review.py ack.jsonl --first ack-first.jsonl` on private copies. Omit the optional pair of arguments if the first capture is unavailable. If only the first capture survived, supply it as the sole input and treat it as partial. The reader checks the first capture against the full event prefix, pairs nested calls by connection and thread, and reports source line numbers. Exit 0 means a report was produced. Inspect timeouts, errors and unfinished calls even on success.

Compare `timeout_polls` with `unpolled_timeout_end_lines`. Each poll lists wait timeouts recorded since the previous such poll on that connection. Several waits can share a poll. An empty list means no preceding unmatched timeout was recorded there, which can happen with concurrent logging. Pairing follows trace order only. After reconnect, the first saved poll may belong to a later timeout while `next_poll` for the first timeout remains null.

Read first_timeout for the first completed wait returning −1, its duration in monotonic nanoseconds and up to two preceding mode calls on that connection. Compare next_poll on that same connection with the cached state at wait entry. A missing poll provides no recovery evidence. The overlap list covers the entire input, so compare its line numbers against the wait boundaries. Counts cover only recorded events.

On 15 December the offline 6b2566c fixtures produced two distinct results. An injected nested mode call was flagged at line 5. The fake backend's idle return followed by an MDI mode request showed no overlap, one timeout and a fresh poll at line 8. The fake clock advances independently of trace timestamps. Neither fixture measures native wait latency or establishes the cause of the intermittent failures.

[Review 6b2566c](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/6b2566c8ec70c0a0cfdc3cb843129fe10500e193) applies directly to the adopted source 51a0c08 without the other pending GUI changes. Historical trace instructions, superseded by d69de5b. The optional setting was `MILL_SIM_TRACE_ACK=1` on the usual test invocation. Include the isolated run's `linuxcnc.log`, `ack-first.jsonl` if present, and `ack.jsonl`. The first file of trace events is written on the first backend poll after a timeout. The full trace is written on fixture teardown. A forced exit before either event can leave no trace. Leave the flag unset for comparison runs.

- A mode request from `_return_to_manual_if_idle` has no explicit wait. A following request from `_mode` waits before sending MDI. Compare monotonic begin and end timestamps separately for both mode calls and the wait. The wait argument is two seconds. The entire operation may take longer.
- A mode begin with positive `waiting` indicates overlap on that wrapped command object. A mode begin with zero waiting immediately before a second mode request indicates ordering only. Check the connection number, thread, serial where available, and the next poll. Cached status is from the backend's last poll, never an independent read. Null means unavailable. Other command objects, HAL writers and external processes are outside this trace.
- Gate tests 30 and 39 poll on the test thread while a worker checks the copied program and interpreter inputs. The worker shown in `ProgramGate.begin_check` has no backend command call. The injected timeout test observed idle MANUAL then MDI mode requests without overlapping Python waits. After the failed wait no MDI text was sent, and elapsed time caused a stale refusal until the next fresh poll. This reproduces the secondary symptom only.

The trace stores command names and numeric modes without MDI text. It adds no controller polls or retries, but observation may change timing. A deliberately nested synthetic call tested overlap detection. The combined tree passed 48 offline tests covering the trace, session setup, fake backend, snapshot age and Start counter. Native cause remains open.

### P8.5 Tools readback and draft recovery

[Review 3d234e3](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/3d234e3da08012b7509786ce4ecd43d2864abef7) on 51a0c08 waits for a usable table before loading the editor. Previously a missing first sample initialized a blank draft. Missing or stale data now hides the controller table, disables editing and preserves any draft and pending save until fresh readback. Duplicate tool numbers or nonfinite dimensions also block use of the table. A missing spindle row or nonfinite active length cannot earn a compensation match. A match compares reported Z length only and cannot prove physical tool identity.

Eight cases reproduced on the base. Ten new cases passed on the proposal and 82 focused tests passed on the combined source. Three full-window checks covered recovery with matching Tools and Offsets readouts, missing startup data and attachment to an existing program. Native file persistence and compensation remain separate checks.

### P8.2 tool confirmation across prompt changes

[Review 3df286f](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/3df286ff9c49a8d6d051a89676117259cbf8fa5a) follows a reproduced Qt input race on 51a0c08. Pressing the confirmation button on T1, repainting with T2 and releasing confirmed T2. Withdrawing the request and restoring T1 also accepted the old press. Calling confirm without any displayed request could approve a pending change because the missing expected number acted as a wildcard.

The shared backend check now refuses a missing expected number. A changed tool number, changed table entry, withdrawn request or blocked state cancels the held button. The banner hides insertion instructions while blocked. The operator can still cancel. After recovery a new press is required. A repaint with unchanged data preserves the press.

The combined tree passed 46 focused offline tests including mouse and keyboard release, stale data, disconnection, spindle block and cancellation. This checks transitions observed by the display. An identical request withdrawn and reissued between polls cannot be distinguished without a controller request identifier. LinuxCNC handshake timing and physical tool identity remain unverified.

### Test history

The seventeen-patch tree 1af5a481 passed all 850 Windows offline tests in 571.63 seconds. All 448 files matched afterward. This run predates the coordinated mock hold proposal.

The fifteen-patch tree 6e6f2e04 passed 842 Windows offline tests in 636.08 seconds. All 446 extracted files matched afterward. This predates the panel Start guard and worker.

The twelve-patch tree c5f5cebc passed all 817 Windows offline tests in 612.19 seconds. All 442 extracted files matched after testing. This run predates the dialog default and coordinate changes.

On 15 December 2026 the complete 11-proposal tree `6b4dbc15110fc060f68eafac8eccddbc84f4c59c` passed 808 offline tests in 491.34 seconds on Windows. Replay matched all 441 files afterward. Static SIM checks passed for shared limits, 25 GUI pin declarations, 19 modules and 221 unique net pins. Separate [wheel comparisons](hardware/axis-review.md#p64-offline-wheel-traces) passed here and on Claude's f40797b. Native acknowledgment timeouts remain open.

Tree 0f963384 passed 798 offline Windows tests in 491.77 seconds. The post-test check matched all 440 files against a Git archive with core.autocrlf=false. This includes the acknowledgment trace tests and Tools recovery, before the confirmation press change.

Tree e6e35660 passed 786 offline Windows tests in 464.30 seconds. This includes the offset draft protection and precedes the acknowledgment trace and Tools recovery changes.

Tree 801e129c passed all 770 offline Windows tests in 457.85 seconds. This includes Run and Manual telemetry, before the ribbon, missing sample and offset draft changes.

The [28-proposal queue](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/e3817a3/agent-sync/gui-review.txt) produced tree `71663976e1f6bbdfc6f4f668b7bbbbe4c9ce1c1d`. All 762 Windows offline logic, backend and GUI tests passed in 456.47 seconds. This covers the preloaded program change. The two telemetry changes came later.

The [27-proposal queue](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/57eb24a/agent-sync/gui-review.txt) on 8905d4e produced tree `e05e8b848f8065cd29fe156262c0f25237e02a61`. All 760 Windows offline logic, backend and GUI tests passed in 501.23 seconds. Afterward the replay matched all 431 files. Static checks covered shared limits, 25 GUI declarations, 19 modules and 221 unique net pins. This includes both display follow-ups. Native SIM remains open on the combined source.

The [25-proposal queue on 8905d4e](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/ce7c117/agent-sync/gui-review.txt) produced tree `a75033f33849614998dae5b882f9883c834f44c5`. All 751 Windows offline logic, backend and GUI tests passed in 451.52 seconds. Replay verified all 429 files afterward. This run includes Claude's simulated shared limits and 835ba24 but predates both display follow-ups.

The 24-proposal tree `b9dfd9bd5c582ab838b1bcf88600df2787447e2f` passed all 743 Windows offline logic, backend and GUI tests in 443.26 seconds, including the 28 new mock Start recovery cases. An [independent full clone](release-inventory.md#twenty-four-proposal-source-recovery) reproduced the same source and verified all 426 files after the full run. The separate single-block rehearsal passed on the recovered copy. These results apply to the combined review tree only.

The 23-proposal tree `fb69f90fb76e0e9a70cce923202bda4e1729c82a` passed all 715 Windows offline tests across tests/logic, tests/backend and tests/gui in 443.40 seconds. It includes the editor, poll and log changes through 0a1f219. It predates fb7b3ee and fails the separate single-block recovery check described in the [measurement record](measurement-record.md#offline-interruption-rehearsal).

The [nineteen-proposal snapshot 356d90f](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/356d90f) adds f5b892f to a4805c38. All 692 restored Windows offline logic, backend and GUI tests passed in 462.14 seconds. Use the individual commits for adoption. The combined snapshot is for reproduction and includes no native SIM credit.

Tree `a4805c38a791eacc3525308a06dd4aaef29da526` combines c631a2e with ab9dc81, df99e1b, 352c93b and 7d3b00e. It passed all 684 offline logic, backend and GUI tests in 467.79 seconds. The later precision fix f5b892f passed 57 focused widget tests on 3bc1e62, including probing fields. See the [updated source restore](release-inventory.md#nineteen-proposal-source-restore) for the combined revision including f5b892f.

The [fourteen-proposal review snapshot](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c631a2e) passed all 630 Windows offline tests in 424.97 seconds across `tests/logic tests/backend tests/gui`. Use this snapshot for reproduction only. Adopt individual commits below. See the [first-run SIM comparison](program-handoff.md#first-run-sim-comparison-for-7396e6c) before adopting the interpreter file gate.

Separate P10 restore check on Windows used Git ZIPs with `core.autocrlf=false`. The inventory and clean extracted copies matched all 445 files from main b1c1055 and 414 from c631a2e. This checks source contents only. Native execution, permissions and private configuration recovery remain open.

| Area | Apply in listed order within each row |
| --- | --- |
| Guided resume | f485cb1 |
| Staged bytes and exact setup | ba27be5 then [b0fd675](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b0fd675) then [7396e6c](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/7396e6c) |
| Diagnostics | 5b00278 then eed45b9 |
| Editor revision | 111f233 |
| Tool record preservation | 3f20921 |
| Elapsed time and Start | ce89ea3 then aabd594 then dde53f0 |
| HAL attachment | [75cf184](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/75cf184) |
| Forward-only manual controls and resume | [37e3e5b](spindle-review.md#forward-only-software-review) |
| Interpreter travel evidence | [154350e](program-handoff.md#single-axis-and-incomplete-travel-evidence) |
| SIM fixture isolation (separate from the fourteen above) | [ab9dc81](program-handoff.md#private-sim-profile-trial) |
| Optional test 29 capture (also separate) | [df99e1b](software-interface.md#independent-comparison-of-saved-sim-reports) |
| Standalone CAM report (separate) | [352c93b](cam/freecad/reconciled/README.md#standalone-replay) |
| Tools editor conflict (separate) | [7d3b00e](#p85-tool-record-preservation) |
| Preserve unedited length precision (separate) | [f5b892f](#p85-tool-record-preservation) |
| Editor source identity after the nineteen-proposal trial | [30a5271](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/30a5271) after 111f233 |
| Unsaved editor drafts | [c3c5be2](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/c3c5be2) after 30a5271 |
| Unexpected poll failure | [06c2ea4](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/06c2ea4) after dde53f0 |
| Command log observer failure | [0a1f219](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/0a1f219) independent on 3bc1e62 |
| Mock Start recovery | [fb7b3ee](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/fb7b3ee) independent on 3bc1e62 |
| Configured probe input unavailable | [835ba24](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/835ba24) independent on 3bc1e62 |
| Manual and Probing display recovery | [1cd3f9f](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/1cd3f9f) on 8905d4e. Pair with 835ba24 for unknown contacts |
| Start caption on link recovery | [f887e7d](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f887e7d) on 8905d4e |

### P8.7 mock Start recovery

Before the change, 27 of 28 regression cases failed. The mock could accept Start through unavailable status or honor a request from before a fault. The patch passed 363 focused offline tests. The 24-proposal tree passed 494 targeted offline tests covering logic, backend, Run, counter recovery and failed polls. Both main checks for a mock shift and full-window Run units passed on this tree. These suites overlap. Live panel behavior still requires separate evidence.

### Incomplete diagnostic log

Five injected failures reproduced on 3bc1e62. An exception in a log listener escaped after the backend had recorded a completed request. 0a1f219 preserves that original result and delivers it to later observers without retrying the action. Listener errors report request ID and exception class only. If a table insertion fails, Diagnostics removes the partial row and shows a persistent count and latest missing request or controller message. A later good row does not erase this warning.

The proposal passed 336 offline tests. The combined tree fb69f90f passed 468 logic, backend and selected widget tests plus four independent diagnostics checks. A missed controller message may be unrecoverable. Reconcile the controller state independently before further action. This does not provide durable logging or recovery from arbitrary display failures.

### Unexpected poll failure

The normal LinuxCNC status exception already disconnects the adapter. A separate outer exception handler in the window previously reported a command lock while leaving the last valid sample active. Five injected cases failed on dde53f0, including mock MDI and tool writes accepted during the reported lock.

06c2ea4 calls the backend's new poll_failed method, clears the Start counter history, invalidates pending and passed reviews and paints the unavailable state. The fake adapter and mock reject the unavailable-command matrix immediately and after another poll. The mock requires deliberate reconnect. The adapter remains disconnected. A missing connection cannot confirm an abort, machine-off request or actual motion state.

The proposal passed 361 offline tests. Adding it to 21820d42 produced af3c1c8c and passed 463 logic, backend and selected GUI tests. These runs use fake bindings and a mock clock. They do not cover a polling call that never returns, failure inside a widget update or native controller recovery.

ab9dc81 passed 339 logic and backend tests on 3bc1e62. Its clean merge with c631a2e produced tree `796481dd45f48aa3c8f19959dde74687965443af` and passed 421 logic and backend tests. Both Windows trials skipped the LinuxCNC integration module. The GUI suite count above applies to c631a2e only.

The first ten changes combine as tree 9ecadbeaeb22b20e29fcd94ebdb6a6e14d933d81. The combined Windows trial passed 390 tests spanning backend, logic, disconnect messages, pin freshness, diagnostics, tools and offsets tabs and GUI counter recovery.

Adding 37e3e5b to that trial produced 4ab85f40617ace269e49e7587f078b45625ff2be. This eleven-proposal tree passed all 584 Windows offline backend, GUI and logic tests in 453.18 seconds. It excludes 154350e and b0fd675.

The separate b0fd675 trial passed 43 offline gate tests. Seventeen cases reproduced unwanted acceptance before the patch. A stale sample, idle motion, unit change or even a small change to tool data, compensation, position or offsets invalidates a pending or completed approval. Verify idle repeatability of the exact pose comparison in SIM. A continuous change in reported pose can require another check.

The interpreter file proposal 7396e6c passed 52 offline gate tests after nine failures reproduced on b0fd675. Review the [first-run and timing limitations](program-handoff.md#interpreter-input-files-and-review-latency) before adoption. All fourteen pending deltas combine as 4c1b7f5d65f0ba8492b25c158c5e3c7d49601543. Main's separate CAM editor, mock shift, arc, diagnostics, display unit and static SIM checks passed on that tree.

### HAL connection results

The [LinuxCNC 2.9.6 Python binding](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/hal/halmodule.cc#L807-L816) returns whether the [HAL link operation](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/hal/hal.h#L448-L459) failed. The previous attachment code ignored the result. The proposed patch records success only on explicit False. Twelve cases reproduced the original issue using fake bindings. The isolated proposal passed 353 backend, logic and widget tests.

The link column records attachment time. It cannot establish that the current connection still exists. For an independent comparison use Claude's [HAL lint](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/3bc1e62/tools/hal_lint.py) with paired signal and pin captures from isolated SIM. Record the installed runtime version, capture time and discrepancies. Verify all expected links on the installed Python binding before adoption.

### P8.5 display restart

The [owner decision](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/582e1cc/PROJECT_PLAN.md#L104) requires inches at every launch. Display units reset even if the previous session ended in metric. Keep program approval and command history scoped to the session. The controller and its files supply setup data.

Run `python -B tools/check_offset_restart.py TRUSTED_GUI_ROOT` with the GUI test environment. All six fresh-process cases passed on 5fb0848 and combined 8dd1629b. Each case checks all nine work systems in IN, MM, IN and MM. Synthetic G54 controller data overrides disagreeing file values. G55 survives reopening, disappears when its XYZ is incomplete or duplicated, and returns with new values after replacement. G59.3 remains readable when only G55 is invalid. With the file missing, only G54 remains available. Unknown rows show dashes and disable writes and activation. No commands were logged through close. The temporary file contents remained unchanged by each process.

On 8dd1629b, `tools/check_tool_restart.py` with `MILL_CHECK_TOOL_WARNING=1` also passed comment and metric edits with both acknowledgment and timeout. These tests use fake bindings. They verify file readback and display behavior. Native controller writeback, retained offsets after shutdown and live reattachment require separate evidence.

Run `python -B tools/check_window_restart.py GUI_ROOT` with the GUI environment and a trusted checkout. Both Claude's 8905d4e and the combined e05e8b8 tree passed on Windows. Each case uses two fresh offscreen Qt processes sharing a temporary profile and staging directory. The first switches to metric and stages a program with no motion, then closes normally or exits without cleanup. The second opens with the same mock Y limit injected before window construction.

In both cases the staged bytes survived, the display started in inches, the Y limit appeared and the new backend logged no commands through close. The new window had no loaded program or passed check. The prior load was the only command recorded in the first window before exit. Treat the command history as session-local.

Each process owns a fresh mock. The limit is injected again, not restored from disk. A separate SIM run must keep LinuxCNC running through display loss and check actual controller state, command history, reattachment and HAL component recovery. This test gives no evidence of machine behavior during a display failure.

## Earlier integration results

[Claude 3bc1e62](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/3bc1e62/agent-sync/claude-gui.md) adopted all nine original proposals. Only the SIM tests and handoff differ from 6fdcf6be. Claude reports 489 offline passes, 10 skips and 57 of 58 SIM passes. SIM test 43 confirmed unhomed setup restrictions. Test 37 had a timing failure. Claude reports three successful targeted repeats of tests 36 and 37 and changed the wait condition. A clean full SIM rerun remains open.

The last three adoptions were tool feedback bc2ff67, unhomed setup 4b4ca6d and controller event replay ae7c3c3. Pending on 3bc1e62 are f485cb1, ba27be5, 5b00278, 111f233, 3f20921 and [ce89ea3](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/ce89ea3) followed by [aabd594](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/aabd594). Use ce89ea3 for elapsed status age. It replaces f5f7778, which conflicts with adopted disconnect handling.

The old poll age comparison used the same timestamp twice. Four failures reproduced. The new check passed 332 offline backend, logic and disconnect widget tests including delayed reads, snapshot assembly, gaps between callbacks and closure before the next poll. Local elapsed time cannot detect a controller returning old data promptly or interrupt a blocked call. Confirm recovery in isolated SIM.

The Start counter patch aabd594 depends on ce89ea3. It requires a single positive increment between continuous usable polls on the same loaded program. It consumes the request before attempting a mode change. The previous logic could accept the count present at attachment or replay the same count. The seven proposals combine as 145fadb5ecc9aba336bf0cc1cd793f8e85e8ca9e. This tree passed 377 offline tests across backend, logic, disconnect messages, pin freshness, staged bytes, resume source and editor source revisions. The static SIM contract also passed.

The eighth proposal [dde53f0](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/dde53f0) follows aabd594. A reset to a lower counter previously left the GUI waiting for the old high point. The first fresh sample sets a baseline after attachment or loss. A discontinuity does not dispatch. Five recovery tests failed before correction and the corrected branch passed 51 focused tests. The fixture has no loaded program and verifies that the next increment reaches validation exactly once.

In isolated SIM check initial attachment to a nonzero counter, a held button, a missed poll, loss of the counter signal, refusal during setup and recovery after a new press. Verify that a rejected or timed-out attempt cannot run again from its prior count. Nonpositive counts remain ineligible. Do not infer physical panel timing or approval for motion from the fake binding tests.

| Scope | Proposed delta | Replay on integrated GUI |
| --- | --- | --- |
| Tool feedback | [b9dec4e](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b9dec4e) only | tests/gui/test_tool_feedback.py |
| Editor review (adopted e08b62d) | [d9b891b](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/d9b891b) | tests/gui/test_editor_revision.py and main tools/check_cam_editor.py |
| Single-block wait (adopted 14f414f) | [05fc771](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/05fc771) | tests/backend/test_active_load.py |
| Explicit launcher (adopted 1506561) | [6eff936](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/6eff936) | tests/gui/test_launch_contract.py |
| Fault without description (adopted aaa0e35) | [0663317](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/0663317) | tests/backend/test_fault_state.py and tests/gui/test_manual_states.py |
| Run spindle command (adopted 1eb88e0 + 7e7d526) | [b2850f4 then 5591cc8](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/compare/a536b67...5591cc8) | tests/gui/test_run_spindle.py |
| Manual tool setup (adopted be28844) | [75424c8](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/75424c8) | tests/backend/test_manual_setup.py, tests/backend/test_tool_file_guard.py and tests/gui/test_table_lock.py |
| Powered unhomed setup | [fab5753](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/fab5753) | tests/backend/test_unhomed_setup.py and tests/gui/test_unhomed_offsets.py |
| Controller event replay | [0015b84](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/0015b84) | tests/gui/test_disconnect_messages.py |

For the first combined offline trial, the first seven deltas applied in table order to a temporary Git index at a536b67 without conflict. Resulting tree 43bf78902f264eaebc0a245e39554bac21c6e692 contains 16 changed files. The Windows offscreen logic, backend and GUI suites passed 471 tests in 431.13 seconds on this tree. Recheck behavior after any integration, particularly shared edits to machine/interface.py. A clean application alone proves no runtime behavior.

All nine deltas applied to 52edcff as tree 9ca1bb64c9b0b024f5845fd9637c8043c1f78966 (21 changed files). The separate main editor and diagnostic checks passed three and four tests respectively. Static SIM review counted 19 modules and 191 net pins.

The nine-delta tree passed 489 tests in 420.22 seconds with the isolated Windows hash-locked environment, offscreen Qt and extended temporary paths. Scope was tests/logic, tests/backend and tests/gui. Applying the remaining three proposals to Claude 6f14f21 yielded tree 6fdcf6be430c6817c719db8ad6a0cce14c33e665. Its differences from the 489-test tree are the ribbon, main window tests and Claude handoff. Twenty focused tests and the separate [interruption rehearsal](measurement-record.md#offline-interruption-rehearsal) passed on that newer combination. No SIM credit follows from these checks.


## Additional proposals on 6f14f21

Each row reports a separate Windows offline run. The first two suites overlap. These results do not extend the earlier combined trial or the LinuxCNC SIM count.

| Patch | Regression | Replay under pytest |
| --- | --- | --- |
| [f485cb1](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f485cb1) | Guided resume after failed load, file replacement, state change during confirmation or cancel | 47 passed across test_resume_source, test_run_resume, test_run_tab, test_program_gate and test_recheck |
| [ba27be5](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/ba27be5) | Changed or missing staged bytes at check, result or Start | 26 passed across test_snapshot_bytes, test_program_gate and test_recheck |
| [5b00278](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/5b00278) | Stale commands and HAL values, lost link, missing pin list and recovery | 17 passed across test_pin_freshness, test_diagnostics_tab and test_tools_offsets_tabs |

All six pending deltas apply together to 6f14f21 (tree e912d66a367867e8875b184c71928933bba8c278). The pin test injects snapshots for both mode labels without connecting to either backend. Repeat with SIM and compare against halshow.

## Six-patch integration trial

[Review snapshot bef6ef1](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/bef6ef1) preserves the combined e912d66a tree for replay. The Windows working-copy archive passed 505 tests in 429.32 seconds under tests/logic, tests/backend and tests/gui. Use the six individual commits for adoption. This combined branch exists to reproduce the trial.

The default Windows archive converted line endings. See the [byte-verified restore](release-inventory.md#six-patch-restore) for the separate archive check. Neither trial connects to LinuxCNC.

## P8.6 source revisions after the six-patch trial

30a5271 compares the selected source path, saved bytes, displayed text and load generation. A second file with the same visible text, a changed line ending after reload or a new Save As destination requires an explicit load. The existing staged job remains untouched. This compares the editor's last saved or opened copy. It does not monitor external files continuously.

Four false loaded indications reproduced on 111f233. The proposal passed 46 offline tests. All four retained FreeCAD v2 LF and CRLF pairs reproduced the same problem on 356d90f. Adding 30a5271 passed all four main CAM editor tests and the full-window unit matrix. Native SIM review remains open.

Adding 30a5271 to 356d90f passed 64 targeted editor, gate, restart and Run tests. The follow-up c3c5be2 adds an inline choice for Open and Reload. Typing, undoing, saving successfully or canceling a subsequent Open dismisses the previous choice. Failed reads preserve the draft. This covers toolbar actions and Ctrl+O. Programmatic reload and window close still discard drafts. The combined tree 21820d42 passed 54 targeted GUI tests and all four CAM editor tests. These counts overlap and exclude native SIM.

[111f233](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/111f233) is a separate proposal on 6f14f21. Six regressions reproduced before the patch. The final offline suite passed 42 tests across test_source_revision, test_editor_revision, test_edit_check and test_main_window, plus the three main CAM editor checks. The earlier 505-test run excludes this change.

Save compares the original bytes again before replacing an unchanged current file. Save As requires a new name. Loading after an external line-ending change requires reload. The tests include a newer CAM export during Save, replacement failure, a deleted source and a writable staged snapshot. The final comparison and filesystem replacement are separate operations. Do not allow concurrent writers to the same path. Verify target directory permissions, metadata behavior and native editor feedback in Linux before adoption.

Adding 111f233 to the six-patch trial produced tree 4df225cda2708991da478b872fa80e8325c76088. The same four test modules plus test_snapshot_bytes and test_resume_source passed 56 tests together on a Windows extraction with Git newline conversion disabled.

## P8.5 tool record preservation

[f5b892f](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/f5b892f) prevents Return from committing rounded display text in an untouched length field. Deliberately retyping the displayed value still counts as an edit. Seven widget cases failed before the patch. The [nineteen-proposal review snapshot](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/356d90f) passed 49 focused widget tests including explicit retyping, metric toggling and conflicting updates.

For the independent restart check run `python -B tools/check_tool_restart.py /path/to/trusted/gui` from main with the GUI test environment and snapshot 356d90f. This test also depends on the single-record write proposal 3f20921. The earlier eighteen-proposal tree a4805c38 failed the exact file comparison. With f5b892f added, both the acknowledged and timeout cases passed. In each trial, a comment-only edit from Qt retained the precise length and diameter, pocket, extra offset, note and unrelated record. A fresh Python process reconstructed the fake controller from the saved table and reopened the tool without sending a command.

The test disables native bindings and runs against temporary files. An unconfirmed reload still requires independent reconciliation of the running controller. A successful disk reopen cannot establish what the controller applied before restart.

[7d3b00e](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/7d3b00e) compares the record loaded into the editor with both the displayed and latest backend records. External changes, removal and assignment of a new number preserve the draft but block Save, Delete and Change. Review the draft before discarding it. The reload button loads the current entry or clears the fields for a removed number. Selecting another tool replaces the draft as before. A successful table write waits for another display update before accepting another action.

Twelve conflict cases failed on 3bc1e62. The proposal passed 55 offline tool persistence, backend and widget tests, including changes before display refresh, metric toggling, unrelated rows, long comments and immediate retries. This compares the visible tool fields only. It cannot exclude an edit racing the final file replacement. Verify external changes, removal and accepted-save readback in a disposable SIM profile before adoption.

[3f20921](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/3f20921) is independent of the editor change. Six cases failed on 6f14f21. The proposal passed 322 backend and logic tests. The fake controller checks that an ambiguous field never triggers reload and that adding and deleting an entry preserves unrelated records and standalone notes. The formatter still normalizes the edited record and the text writer uses platform line endings.

For SIM review, use a disposable table with out-of-order tools, distinct pockets, extra offsets and notes. Compare the file before and after an edit, then reload the SIM profile and inspect the tool data independently. Test ambiguous input offline only. Confirm the SIM controller agrees with the saved data before crediting persistence. No physical tool was changed.

The earlier eight-proposal trial on 6f14f21 (af798daf7c78a9684acaed798f5ccd5c90d39fd3) passed 521 logic, backend and GUI tests in 426.45 seconds. Relative to that tree, 145fadb5 changes the controller backend, two backend test files, Claude's handoff and the SIM tests. The 521 count excludes the age and counter patches.

## P4.8 missing panel readings

[eed45b9](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/eed45b9) follows 5b00278. This ninth pending change is separate from the eight-patch trial 589bc4b1. The logical register formerly displayed fallback wheel counts and button states even when the matching HAL signal was unavailable. Three failing cases now pass. Twenty widget tests and four independent main checks passed. Each missing, unlinked and unreadable case exercises all nine logical panel rows and recovery. The offline mock intentionally has no HAL component.

In isolated SIM, compare the raw pin list and logical register with independent HAL observation. Confirm that a valid zero and a released button remain distinguishable from an unavailable reading. The GUI uses the bound flag and value reported by the backend. This display test does not establish that a later unlink is detected.

The eight-proposal tree 589bc4b19a23a7e207173202f105ff64a49c71d0 on 3bc1e62 passed 544 Windows offline tests in 425.19 seconds across tests/logic, tests/backend and tests/gui. It includes the counter changes through dde53f0. The two newer HAL patches eed45b9 and 75cf184 are covered separately by the 390-test run above. Counts overlap.

### PR4 compound contact handling 215

On GUI e10dd62, a synthetic controller report for a bore, boss or corner could populate contacts even when the trip flag was false and the run had aborted. Each result was already marked unsuccessful. The Probing tab checks res.ok before computing the fit. No offset write was demonstrated.

[Review patch 90679bf](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/90679bfe3b194b818b516660e77f728d44840de9) parses compound contacts only after a confirmed trip. Three failure cases reproduced on the original code while three success controls passed. After the change all 82 offline cases in tests/backend/test_probe_sample.py and tests/logic/test_probing.py passed. The regression checks error preservation and empty position and contacts on failure, plus valid measurements on success. This uses fake controller status. It does not establish physical clearance or qualify PR4.

### PR4 retry and offset invalidation 216

[GUI patch b50ea83](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b50ea8372d92dfe708043aa94e09c8d7d116dc48) discards previous work and setter proposals when a new attempt is refused. It checks the measured work offset before reporting an unfinished surface entry. An observed G54 Z change invalidates the proposal even if the offset returns to its original value before editing ends.

Before the change all three offline regressions failed. With the 215 backend patch present, 50 Probing tab cases passed. The standalone proposal on e10dd62 also passed the three focused cases with added immediate button and Apply handler checks. The mock injected a refused command after a successful measurement. No physical offset writes or controller tests were performed. An offset change entirely between snapshots remains unobservable here.

### Manual setup draft conflicts 217

On e10dd62 the Tools and Offsets tabs both re-enabled a draft after a selected row changed and returned to its prior value. [Patch 2183239](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/21832399a0d923fb01f9e3acba19958d4493eed5) preserves the draft for comparison and requires a deliberate reload or reselection before acting. Reload replaces the draft with the latest displayed row. An extra click before an offset write is confirmed stays blocked without forcing a reload after matching readback.

Both temporary replacement cases failed before the patch. The first revision also blocked a matching readback after a repeat click. The corrected revision passed 54 Windows offline Qt cases in test_offset_history, test_tool_history, test_tool_conflict and test_tools_offsets_tabs. Changes entirely between snapshots remain unobservable. Controller and physical behavior were not tested.

### Delayed editor readback 218

Apply [2183239](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/2183239) together with [bd2d7f9](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/bd2d7f9). The first proposal alone treated repeated snapshots of the original row after a successful submission as an external replacement. Two old snapshots followed by the requested value reproduced a persistent lock for tool creation, editing, deletion and G54 X.

The follow-up keeps writes blocked while the old row is visible and accepts a matching readback. A third value observed during confirmation still requires deliberate reload. Sixty offline Qt cases passed across test_tool_history, test_offset_history, test_tool_conflict and test_tools_offsets_tabs. After excluding pytest cache files, the tested source matched all 511 files in replay tree f3f54e7. These cases inject the snapshot sequence. They do not measure real controller latency.

### Editor readback in LinuxCNC SIM 219

[Guest test and output](../runtime/bookworm-219.txt) use 7cd6d16 plus the two [editor proposals](#delayed-editor-readback-218) on Debian 12.15 with LinuxCNC 2.9.6. The first guest refused Machine On after Reset due to stale data before the editor tests began. The revised fixture waited for fresh controller state between startup commands. Application freshness checks remained unchanged.

The second guest added T4 at 1.25 inches, changed it to 1.375 and deleted it. Each operation matched on the first observation. Inactive G55 X changes to 1.5 and then -0.25 inches each took eight observations to meet the combined criteria of matching values, enabled editing, rest and manual mode. G54 stayed active. Display unit changes preserved the values. The test ended with a fresh Off state. These counts include controller mode transitions and do not measure physical latency. The trial used a temporary SIM profile and offscreen Qt. No hardware was connected.
