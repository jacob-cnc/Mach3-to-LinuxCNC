# Software interface · A · mock first

## R14 | Manual change review, GUI 5c68fe7

The simulated request, tool number, explicit acknowledgement and request release are suitable for simulation. Do not assign a new physical input. I10 Start and I11 Pause must never acknowledge M6. A spindle command of zero cannot establish physical standstill.

Keep live changes blocked pending independent review of access, spindle coast, axis retention, unexpected restart and the existing stop circuit on E03 and E05. In simulation test held Start, a changed tool number, loss of GUI, abort, E-stop, stale acknowledgement and reconnect. None may complete a new request automatically. Confirm release before another change. Keep probing and measurement disabled until separately qualified.

[Register](hardware/io-register.md) IDs identify logical functions. Use a translation layer in machine/ so GUI code never addresses Mesa pins. This is a proposed contract for Claude's first branch. Do not merge the old board profile.

| Source | Mock representation | Required behavior |
| --- | --- | --- |
| I10 / I11 | Debounced button states | One fresh Start edge after release. Idle requests validation, eligible pause resumes, single block advances once, running ignores. Pause requests hold. Future live HAL owns pause and resume, with no duplicate GUI dispatch. |
| P00–P02 | Signed count per wheel, XYZ order | Preserve each count origin. Rebase on reconnect or re-enable. Reject motion outside eligible manual state. |
| P06 and software mode | Detent ID and Incremental or Velocity | Select physical scale or sensitivity. Apply mode change at rest. No dialogs, no change of physical response on IN/MM. |
| P03–P05 | Feed, spindle and rapid request plus applied value | Indicate invalid or stale selection. Use simulated ranges until approved. |
| I09, I14, I16–I17 | Separate status and validity | Missing, stale or faulted mandatory status blocks commands. Never infer a permissive from absent data. |
| I12 / I13 | Optional device present, selected, active | Both absent is valid for manual operation. No probing when ambiguous or unavailable. |
| M01–M06, S01–S02, O00–O03 | Read-only diagnostics for GUI | No widget drives a raw output. Report commanded and measured quantities separately. |

Each snapshot carries mode, freshness, sequence number, machine state and fault reason. Commands receive a unique request ID and explicit accepted, rejected or timed-out result. Never retry motion on reconnect. Mock is explicitly selected and cannot establish live outputs.

## R17 | Selected probe release and outside cycles

Reserve LinuxCNC motion.digital-in-00 (M66 P0) for the selected probe release signal in SIM and the proposed LIVE HAL plan. It shares probe-input with motion.probe-input after selection. This consumes a software input only. Keep I12 and I13 distinct, retain independent wrong-device handling and leave I15 spare. Do not reuse P0 for unrelated waits. Missing or invalid selection must never be interpreted as proof of release. LIVE probing remains disabled.

For boss and outside corner cycles in SIM, require the highest stock or fixture obstruction in the planned traverse region, including clamps, expressed in the same active coordinates as the tip clearance. Allow a session-only manual value when setup data is absent. Require finite values and a strictly positive margin above that height, plus the existing geometry, travel and tool checks. Invalidate the clearance confirmation on changes to the setup, tool, compensation or work frame. A height check alone does not establish side clearance or holder fit. Exercise missing, equal, above and below cases in inch and metric, retaining obstruction and failed-release tests. Keep corners axis-aligned and reject rotated systems. No physical margin or hardware release is implied.

## Panel reconciliation with Claude b077fa6

Use the [panel contract](hardware/panel-bom.md#decode-contract). The mock currently initializes feed at 2/3 travel and spindle at 5/7 for 100%. For proposed center-detent knobs map normalized 0, 0.5, 1 to feed 0%, 100%, 150% and spindle 50%, 100%, 120% in two segments. Update inverse mapping, startup and midpoint tests together. Ranges remain mock-only. Decode one-of-four contacts to logical detents 1–4 before passing to the backend. Keep the coarse jog setting simulation-only pending review.

## First demonstration

- [x] Start offline in inches. Show a persistent mock banner. Display 0.001 in as 0.0254 mm without changing stored scale or issuing a command.
- [x] Exercise each wheel, mode and knob position. Confirm no deferred counts after re-enable on the offline review build. Published fc52c30 still fails transient fault cases.
- [x] Exercise a held Start, pause, single block, stale data and reconnection. Record the [mock command log](#offline-panel-command-log).
- [x] Show missing probes without blocking manual setup. Keep editor work separate from controller state.
- [x] Document commands to run tests, limitations and requested interface changes in the [Claude branch handoff](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/fc52c30/agent-sync/claude-gui.md). See Launch, Interface requests for Codex and Limitations. The command comments include historical test counts. Use the latest dated results for coverage.

## Offline banner and jog increment

Run `python -B tools/check_wheel_trace.py TRUSTED_GUI_ROOT` in the mock test environment. All three checks passed on published fc52c30 and combined 10aef681. The offscreen window began in inches without a command. The OFFLINE MOCK label stayed visible across tabs. On the Manual tab, selector position 2 displayed 0.001 in per count, 0.0254 mm per count and then 0.001 in per count. Both toggles preserved panel state, axes and command history. One subsequent X count moved the mock 0.001 inch. The increment label has finer precision than the metric position display. Physical panel visibility and scale remain unverified.

The [proposal 40](gui-integration.md) mock regression covers X, Y and Z in incremental and velocity modes across all six selector positions. Each case injects four wheel counts during stale data, a mandatory I14 fault or a disconnect, both with and without an intervening poll. After recovery it checks unchanged axes, returns reserved positions to position 2 and requires a fresh count to move. The 36 cases cover 216 combinations. Physical and native SIM recovery remain open.

## Manual setup without probes

[Proposal 75](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/6881a1f5aa3c5864bb4e8fb302a823db2935d279) repeats the no-sensor tool and G55 workflow using the offline factory with the SIM positive home coordinates. Inch and metric cases both exposed the earlier zero-home discrepancy. Eight targeted offline tests passed after alignment. The independent demo run used an interior datum and reached RUNNING then PAUSED through the simulated panel. Tool changes, home coordinates and panel behavior still need native and physical evidence.

All four tests in `tools/check_wheel_trace.py` passed on fc52c30 and the proposal 40 review tree 60fe310b. The mock presented I12 and I13 as absent. Manual and Probing both displayed “not installed” for each device. Probe and Measure tool were disabled. X, Y and Z touch-off buttons set the expected work coordinates without changing the corresponding machine positions. Opening and previewing a different metric job kept the selected inch job path and bytes intact. Only the three touch-off commands appeared after loading. This demonstrates the offline interface. The transient wheel correction still requires adoption and the native panel needs separate qualification.

## Offline panel command log

Run `python -B tools/check_mock_shift.py TRUSTED_GUI_ROOT --panel-log NEW_FILE.json` in a fresh mock test process. This enables the single-block trial. Use the exact flags shown to reproduce the request numbers. Other trials in the same process consume additional IDs.

Published GUI 3d4ec76 and review tree 57d9dcef produced the same [G20 and G21 rows](panel-commands.json). Each row contains request ID, command, status, arguments and reason. Wall-clock times are omitted and the temporary program path is replaced with `<fixture>`. The backend handles panel edges internally, so Pause and individual step presses appear in the state assertions in [the rehearsal](../tools/check_mock_shift.py), outside the command rows.

The first Start request was accepted. The mock paused during X and entered single block. Holding Start across stale recovery and then across a disconnect and reconnect left the axes stationary in step wait for six simulated seconds after each recovery. A deliberate replay during disconnection was rejected. Subsequent release and press cycles advanced X, Y and program end separately. This trial uses synthetic motion and a fake clock. Native SIM panel and physical checks remain separate.

## Manual coolant · Review D

Both pumps are operated manually. Do not bind flood or mist to hardware or show a pump as running from a program request. Operator prompts must distinguish manual action from controller status. O04, O05 and I15 are spare. Revisit automation only on owner request.

## P8.4 running and paused display units

Proposal 22 [9daf8d6](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/9daf8d6) adds an optional endpoint display check to native SIM test 16. In the isolated GUI test environment with PyQt5 and pytest-qt, run the suite in its usual order.

~~~sh
QT_QPA_PLATFORM=offscreen MILL_SIM_CHECK_DRO=1 tools/run_sim_tests.sh -s
~~~

Require test 16 to pass and retain the line `P8.4 verified both SIM endpoints in IN and MM, work and machine frames`. The ribbon replays the two final snapshots in memory after the existing endpoint comparison. It checks signed XYZ text through IN, MM and IN again in work, machine and work frames. It issues no commands and does not exercise a unit change during native motion.

Windows passed both synthetic endpoint cases with nonzero work offsets on the isolated patch and combined tree bb558457. The combined tree also passed check_run_units.py. Native SIM skipped on Windows.

Proposal 23 [b86e3fc](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/b86e3fc) depends on 22. With the same option, require test 07 and the marker `P8.4 verified paused and resumed SIM readouts in IN and MM` as well. The test checks a paused snapshot before the second held-position measurement and a running snapshot after resume. Both tests now check the feed text, interpreter units and program state on each display change. Each snapshot gets a separate ribbon without a backend connection. This leaves continuous full-window SIM behavior open.

Six synthetic cases covered idle, paused and running states with G20 and G21. Combined tree 3168e179 passed those six, three ribbon history checks and check_run_units.py on Windows. The native module skipped.

Run `python -B tools/check_run_units.py /path/to/trusted/gui` with the Windows mock dependencies. This exercises the full offscreen window and a fake clock. The four cases pair G20 and G21 programs with inch and metric initial displays. Each switches units while idle, running, paused, resumed and complete. The test compares displayed work coordinates with the mock snapshot, checks the nonzero work origin against known machine coordinates, and verifies that toggles issue no backend command. Each case requires a single program dispatch, unchanged tool and offset data, unchanged staged bytes and the same final position.

All four cases passed on Claude 3bc1e62 and the combined review 356d90f. The synthetic buttons are held across two 100 ms clock advances to let the mock recognize a press. This is a mock test interval only. LinuxCNC SIM, physical panel timing and measured motion remain open.

### P8.3 work-coordinate projections

The expanded run matrix in `tools/check_run_units.py` passed on fc52c30 and 313acd04. The synthetic path starts at work zero with machine origin offset (2, 2, −1) inches. Its three successive endpoints in work inches are (0.25, 0, 0), (0.25, 0.5, 0) and (0.25, 0.5, −0.125). For G20 and G21 sources with each initial display unit, the check reads the plotted data on Edit and Run in XY, XZ and YZ. It compares each segment with independent expected vertices, checks the axis captions and compares the Run marker with the mock work position. Highlighting follows the source block during motion and pause and clears at completion. Projection changes and unit toggles issue no commands. This covers the offscreen plot data for linear travel. Native SIM, visual readability and physical position remain separate checks.

### P8.3 override and current-line rehearsal

The same command now runs four additional jobs combining G20 and G21 with both initial displays. On Windows, all eight cases passed on published fc52c30 and combined 60fe310b. The mock uses a synthetic one-inch feed leg followed by a one-inch rapid leg. The fixture compares measured changes in mock coordinates over 200 ms with the expected distances and checks the Run line counter, the ribbon feed units and commanded RPM. It covers 0, 50, 100 and 150 percent feed, 50, 100 and 120 percent spindle and all four assigned rapid positions. Rapid travel continues at its selected fraction with the feed override at zero. Completion clears the active line and spindle command. No new backend command appeared after the initial program dispatch.

With all three inputs missing during the feed leg, Manual showed the rapid selector settling, then marked each request invalid and displayed the retained applied percentage separately. Run displayed the retained 100 / 120 / 25 percent values. The test checks the settled state 350 ms after observing the contact change to avoid sampling exactly at the mock's 250 ms transition. Valid inputs cleared the warnings. This is offline evidence only. Actual controller behavior on signal loss and physical timing remain open.

## P4.8 commissioning display acceptance

### Controller SIM acceptance on 16 December 2026

[Panel and readout transcripts](sim-panel-113.txt) use [83f8077](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/83f8077fd24785c434b5fd59703a9e1c4b5e77c3) in independent Debian 13 guests with LinuxCNC 2.9.4 and offscreen Qt. These results cover the commissioning interface in simulation only. They do not verify the installed panel, stop chain or scale response.

| Evidence | Observed behavior |
|---|---|
| panel113, tests 01–12, 16, 20 and 29 | All 15 passed. Wheel scale and invalid selections, mode return, Start dispatch, Pause, single block, overrides, Abort, simulated stop lockouts, endpoint equivalence and HAL lint. |
| dro113 then dro114, MILL_SIM_CHECK_DRO=1 | Running 07 immediately before 16 correctly rejected a load during an active program. Include test 10 to abort the resumed demo before loading another job. With 07, 10, 16 and 29 all four passed. Paused and resumed readings matched in both units. Both fixture endpoints matched in work and machine frames. |
| [Window recovery](gui-integration.md#review-110-start-pose) and [command history](cam/gates-112.txt) | Injected stale and disconnected snapshots cleared or marked readings, disabled tool saving and recovered without sending commands. An interpreter failure appeared once after command acceptance. |
| Offline check_diagnostics.py on 83f8077 | All eight passed, including missing rows, interrupted snapshots, distinct output commands and feedback. The register, log and HAL tables disable editing. Diagnostics actions select details, save a log or capture a reading. No raw output button was found. |

Both saved test 29 pairs passed the independent checker after correcting the latch direction below. Their original UTC intervals and SHA-256 digests accompany the transcripts. Raw reports stayed local. HAL inspection remains independent of the GUI. A simulated panel event exercises software behavior only.

### Full-window status recovery

[Proposal 78](gui-integration.md#proposal-78-for-claude) passed the Windows offscreen test in tests/gui/test_window_recovery.py with fake LinuxCNC status and HAL imports disabled. The complete window used the SIM adapter. A delayed poll marked retained readings stale and disabled tool saving. One fresh poll restored the display. A status exception left the last XYZ labelled as historical, the cycle state unknown, 39 blank command cells and 39 unavailable readings. Restoring the status source alone kept commands locked. Reopening the client restored fresh data with no command replay.

The native module skipped on Windows. Only the native variant requires the 25 actual SIM links. This injects a client failure and leaves the controller running. Controller restart and physical link loss remain separate.

### Independent comparison of saved SIM reports

Use the paired script-format pin and signal reports from a single isolated SIM session with the GUI attached. Record the GUI commit, LinuxCNC version and capture times. Compare both using the GUI branch's [HAL lint](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/3bc1e62/tools/hal_lint.py) for writer and net rules and the following check from main for complete GUI coverage.

~~~sh
python -B tools/check_hal_capture.py --pin pins.txt --sig signals.txt
~~~

Both files are required. This checker only reads saved data. It follows the [LinuxCNC 2.9.6 script report layout](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/hal/utils/halcmd_commands.cc#L1724-L1844). Require all 25 GUI pins with expected type, direction and signal, the reviewed endpoint sets, and reciprocal links in both reports. It deliberately ignores sample values because the two captures are sequential. Compare dynamic values separately with the displayed logical ID during SIM testing.

Record mismatches and repeat the pair if topology changed during capture. Synthetic tests establish parser behavior only. See the controller SIM results above for paired reports.

Use a reviewed GUI revision with [interpreter isolation](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/d69de5b) and the [capture helper](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/df99e1b). Run test 29 from that checkout on the isolated SIM host. Set `main` to the absolute main checkout path. Record the exact GUI revision and LinuxCNC version alongside the private evidence.

~~~sh
set -eu
parent=$(mktemp -d)
capture="$parent/test29"
echo "HAL evidence directory $capture"
MILL_SIM_HAL_CAPTURE="$capture" bash tools/run_sim_tests.sh -k test_29_hal_lint
python -B "$main/tools/check_hal_capture.py" --pair "$capture"
~~~

Require one test to pass and all 25 GUI links to match. The optional export saves the same text used by HAL lint before its assertions, so a complete pair can also document a failed test. A new absolute directory is required each time. Keep the two reports and `pair.json` together. The replay verifies ordered UTC timestamps and file digests before checking topology. This detects accidental file mixing but cannot prove session identity. Without the environment variable, test 29 writes no capture.

The 83f8077 SIM reports show 41 peer pins on 25 signals. Seven are OUT, 33 are IN and the flipflop pin tc-ack-latch.out on tool-change-acked is I/O. Both reports show the bidirectional arrow. The original checker inferred OUT from the writer role and rejected both captures. Require I/O for that pair alone. The checker rejects a reversed direction even when both reports agree, and flags extra links visible on only one side. Review directions when the profile changes.

### Display checks

The seventh offline check passes synthetic signal and pin reports through the GUI test 29 capture helper and reads its output with the main verifier. It checks command order, all 25 links and refusal to overwrite an existing pair. Duplicate metadata keys at either level invalidate the pair. All seven checks passed on 7469cf96. This round trip substitutes a fake command and supplies no native HAL observations.

Run `python -B tools/check_diagnostics.py GUI_ROOT` from main in the GUI test environment with a trusted GUI checkout. It exercises the diagnostics widget and an offscreen main window with the mock backend. Keep the two checkouts separate so the reference is main's current register.

All eight checks passed on Windows against published 5fb0848 and combined b9b0c811 through proposal 52. Across ten disconnect and reconnect cycles the mock rejected 1,000 requests. A separate listener raised ten exceptions before display delivery. The next listener received all 1,000 distinct results in journal order. The widget retained all 1,010 expected rows including ten identical controller messages. This checks a finite burst with a disabled mock machine. It leaves long-shift memory use and native delivery unmeasured.

The sixth check populates all 39 rows, including synthetic direction values, and supplies two fabricated HAL pins. It checks stale labels, clearing on connected MISSING and disconnect, then exact recovery after each loss. A linked zero stays distinguishable from an unlinked pin. On Windows, f40797b failed the connected MISSING check by retaining stale readings. All six passed on a copy with only [88774d6](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/88774d6) applied and on the combined tree cb70844b. A restore of unpatched f40797b with this newer checker should record a failed gate pending review. These results cover widget rendering only.

On 15 December 2026 all five tests passed on Claude's f40797b and the proposed 6b4dbc15 tree. The full window received six distinct command results and seven synthetic controller messages. Three identical messages arrived over two polls. The log retained their order through a unit toggle, stale data, link loss and reconnection. Stale and disconnected requests reported the respective link reasons.

Two injected failures writing the last column removed the partial rows and left a visible count of two missing entries. Eleven complete rows remained in order. The backend journal still held all six requests with no retry. The missing controller detail was lost. Native error-channel delivery and SIM acknowledgment timing require separate evidence.

| Check | Evidence through 52edcff | Remaining acceptance |
| --- | --- | --- |
| Logical I/O | All 39 IDs, names, functions and directions matched main including three spares. Register, HAL and log tables disable editing. | Independently compare the displayed HAL links to SIM and verify that no raw output control exists. |
| Feedback | Injecting O00 commanded true and measured false displayed ON and off separately. An explicit unknown measurement displayed --. | Repeat on missing signals and interrupted snapshots. |
| Missing row | At a536b67 an omitted O00 cleared, a stale measurement was marked, disconnect cleared all 39 rows and the HAL table, and reconnect restored O00 without a command. | Verify full-window behavior with SIM loss and recovery. |
| Command log | At 0879958, three mock results (rejected, timed out, accepted) retained distinct IDs, arguments and reasons through disconnect and reconnect. No extra request appeared. | Claude reports SIM test 42 recorded an interpreter rejection after GUI acceptance. Review disconnected replay below. |
| Mode, position and jog | Offline 52edcff tests cover inch/mm positions, stale and disconnected labels, banner, keyboard exclusion and release on deactivation. Claude reports matching G20/G21 SIM coordinates. | Observe full-window recovery and actual panel behavior separately. |

The missing-row case is synthetic. It does not demonstrate an actual controller disconnect or a command being sent. No physical acceptance is implied.

At [52edcff](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/52edcff/agent-sync/claude-gui.md), 44 offline diagnostics, keyboard and main window tests passed on Windows with extended temporary paths. Four independent register and log checks passed. SIM test 42 is Claude's evidence.

A separate fake LinuxCNC error channel delivered identical text twice on distinct polls. Three disconnected polls then inflated the display to five rows. [0015b84](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/0015b84) clears transient events when retaining disconnected state. Both real events survive, the last pose is retained and no controller request is sent. The backend and focused GUI suite passed 114 tests. Repeat with SIM link loss after integration.

### P4.8 configured probe input loss

[835ba24](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/835ba24) uses the same HAL sample for the pin list and both device displays. For a configured I12 or I13, a failed read, missing value or missing link must show unavailable in Probing and Diagnostics. The common probe cycle check must refuse each cycle family while either configured contact is unknown. When a reading returns, verify contact and clear separately. Unconfigured devices must still read not installed.

All six fake HAL cases failed on 3bc1e62. Both the individual proposal and the combined 25-proposal tree passed all six. The latter also passed the four independent diagnostics checks. Repeat in native SIM. These checks do not test a failure during an active cycle.
