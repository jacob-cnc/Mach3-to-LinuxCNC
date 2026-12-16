# P8 operator workflow report

**Offline review only.** The Windows rehearsal used the [queue at a406da5](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/a406da5/agent-sync/gui-review.txt) through proposal 50, tree `7a34071524be76c2a86f84fcf919e90d559f776f`. The [reuse comparison](reuse-review.md) passed again on Claude's 5fb0848 against Industry CAM ff97050. Neither the palette nor the four adapted editor classes changed in the queue.

## Controls to preserve

P0.2 records the intended operator sequence for this conversion. The local Mach3 installation never commissioned this mill. No historical operating procedure is inferred. This table covers the offline workflow and the controls to retain. Physical procedures and owner acceptance remain open.

| Stage | Controls and expected result |
| --- | --- |
| Cold start | Check the mode banner, connection, fresh status, units and outstanding faults. The mock starts unreferenced with no loaded file or queued Start. Reset, power and Home All are distinct actions. Preserve the independent stop and reset chain. |
| Reference | Show homing state per axis and machine versus work coordinates. Each positive switch doubles as home. Preserve the fixed XYZ wheels P00–P02, jog mode and P06 selector. Do not substitute keyboard jogging. |
| Datum | Choose the work system explicitly. Touch off axes individually and recheck the work origin. IN/MM changes the display while literal MDI retains its own units. |
| Tool change | Show the requested and current tool, table and active compensation. Confirm the matching prompt or abort. A new request needs a new confirmation. Start and Pause cannot acknowledge a tool. Probe and setter are optional. |
| Program | Review the selected revision, setup and preview. Preserve P03 feed, P04 spindle and P05 rapid controls. Keep spindle cooling and machining coolant independently manual. |
| Pause and recovery | Preserve I10 Start, I11 Pause, single block and abort. Compare the state transitions below. A lost link requires reconciliation of the actual job and tool state. |
| Shutdown | In the mock verify completion, record faults and request machine off before closing. For the actual machine retain the [shift record](maintenance-guide.md#shift-record) and approved shutdown procedure including independent pump status. |

## Review 79 editor and panel evidence

Windows offline replay used restored GUI [913a49b](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/913a49b). The [FreeCAD widget](cam/decision.md) edited, undid, redid and reopened eight temporary copies. Their raw bytes and SHA-256 digests matched the [retained Windows set](cam/freecad/reconciled/windows/SHA256SUMS). The 0.329 second widget loop excludes startup. The harness performed disk I/O. Desktop menu operation remains unverified.

Seven checks in `tools/check_cam_editor.py GUI_ROOT` passed, including platform-specific line endings and active revision protection. From the restored GUI, 28 tests passed across tests/backend/test_auto_drain.py, tests/backend/test_active_load.py, tests/gui/test_active_revision.py and tests/gui/test_editor_revision.py. The mock required explicit reload and load after an external change. Only a fresh Start ran the replacement. Protection while running, paused and waiting for a single step was exercised separately.

Both panel-log and fault runs of check_mock_shift.py passed again. The new panel log matched the retained SHA-256 below. The [setup card](offline-setup.md) covers the separate no-sensor run on this tree. These results close the offline P8.6 and P8.7 exercises. Native SIM and physical acceptance remain separate.

## Review 80 plotted work ranges

[Proposal 80](gui-integration.md#proposal-80-for-claude) gave matching Edit and Run labels for all four retained FreeCAD v2 files. X reached ±1.5625 in and Y ±1.0625 in. Minimum Z was −0.2500 in. The G20 files displayed +0.1968 in maximum Z and the G21 files +0.1969 in, reflecting source precision and four-place formatting. Compare the actual program values for close calls. These are plotted points only.

The combined source tree d1d702a9 on 06cd0a2 matched 494 file hashes. Nineteen offline checks passed in test_inspect_overlay, test_plot_ranges, test_manual_states, test_run_telemetry and test_editor_layout. The range checks use absolute and incremental blocks, both input units, repeated display toggles, an off-path tool marker, a changed draft, unsupported code and unloading. P8.3 native qualification remains open.

## MVP 79 setup rehearsal

Follow the [offline setup card](offline-setup.md) with the [restored preview](release-inventory.md#mvp-79-source-recovery). Two GUI cases cover inch and metric setup without sensors. The backend cancellation case independently verifies wrong and late confirmation refusal, Abort and a fresh T2 request. These are separate automated observations. A complete manual walkthrough and native SIM rehearsal remain open.

## Operator sequence and results

| Plan | Rehearsal and observed result | Evidence |
| --- | --- | --- |
| P8.1 | Checked command availability across idle, running, paused, single-block wait, fault, stale and disconnected states. Keyboard navigation and focus tests ran offscreen. | [Manual matrix](manual-states.md) |
| P8.2 | With both sensors absent, entered tool data in each display mode, confirmed T1, established G55 XYZ and confirmed T2. Work Z changed by 0.375 inch with unchanged machine position. | [Setup and cancellation](manual-states.md#manual-setup-without-measuring-devices) |
| P8.3 | Compared projections, overrides and completion. The paused SIM showed motion line 4 while the interpreter was on 5 and reading 6. Both pumps remain manual. | [Run comparisons](software-interface.md#p83-work-coordinate-projections), [SIM read-ahead](gui-integration.md#review-116-run-units-and-motion-line) and [restart cases](program-handoff.md) |
| P8.4 | Exercised G20 and G21 in both displays, repeated toggles, mixed blocks and literal MDI. Rejected MDI retained the prior work system and compensation. | [Display contract](software-interface.md#p84-running-and-paused-display-units) |
| P8.5 | Fresh and abrupt offline restarts returned to inches without restoring approval. Checked fault details, link loss and log recovery. A clean LinuxCNC SIM restart preserved all three tool records and inactive G55. | [Display](gui-integration.md#p85-display-restart) and [SIM controller](offline-recovery.md#linuxcnc-sim-restart-115) |
| P8.6 | Changed the source externally during running, pause and single-block wait. The staged job finished at work Y1 inch. Only explicit reload, load and Start ran the new revision to Y0.5. | [Active job tests](gui-integration.md) |
| P8.7 | Replayed idle Start, pause, fresh resume, single step, fault, stale status and reconnect. The new G20/G21 panel log matched the [stored rows](panel-commands.json) byte for byte. | [Cycle recovery](program-handoff.md#p87-active-cycle-recovery) |

### Lathe comparison

The [pinned lathe table](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050f57cd532e6461fd790b5679ba55b200d2/industry-cam.hal#L254-L288) assigns a fresh idle press to GUI validation, a paused press to resume, a single-block press to one step and a running press to no action. Red requests hold. The mill mock exercises those outcomes. A display-driven mock cannot prove that hold works independently of GUI polling.

**Resolved offline, native confirmation pending.** Review 79 rejects replacement and Start while the AUTO queue is nonempty or position is unsettled. Missing queue or position status also blocks replacement. The original failure follows for comparison. At 5fb0848 the fake LinuxCNC adapter reported idle and requested Manual mode when the AUTO interpreter was idle with three moves queued, or with an empty queue and position still unsettled. It accepted replacement of the active file in both cases. Treat the distinction between interpreter idle and completed motion as an explicit native SIM review item.

## Independent diagnostic procedure

1. Record the main revision, GUI tree, test environment and evidence class. Use a disposable offline checkout and fresh evidence paths. Check the [review queue](gui-integration.md) against the actual source before and after testing.
2. Run the offline checks below from main. Compare the new panel JSON against the stored rows, including order, request IDs, arguments, result and reason. Keep duplicates and missing rows visible. A changed baseline requires investigation.
3. Compare the 39 logical IDs against the register. Check commanded and measured values separately. Verify that a missing reading clears and a restored zero displays as zero. Preserve any incomplete-log warning. Synthetic HAL reports test the comparison tools only.
4. For native SIM, obtain the independent signal and pin pair using the [saved report procedure](software-interface.md#independent-comparison-of-saved-sim-reports). Retain the raw reports, test exit status and verifier output together. Compare the same sample's active work system, XYZ, tool, compensation, queued motion and completion with controller status. Record disagreement even when the GUI looks correct.
5. Keep native SIM, physical observations and offline evidence separate. Native queue drain, display-independent hold, controller reattachment, target readability and measured positions remain open. No physical release follows from this report.

## Reproduction

Use the GUI test environment with a trusted extracted tree as `GUI_ROOT`. Use an unused path for `NEW_PANEL.json`. Enable `MILL_CHECK_TOOL_WARNING=1` for the tool restart check.

```text
python -B tools/check_diagnostics.py GUI_ROOT
python -B tools/check_link_recovery.py GUI_ROOT --elapsed
python -B tools/check_mock_shift.py GUI_ROOT --panel-log NEW_PANEL.json
git diff --no-index --exit-code docs/panel-commands.json NEW_PANEL.json
python -B tools/check_mock_shift.py GUI_ROOT --fault
python -B tools/check_display_units.py GUI_ROOT
python -B tools/check_run_units.py GUI_ROOT --circles
python -B tools/check_resume_prompts.py GUI_ROOT --circles
python -B tools/check_window_restart.py GUI_ROOT
python -B tools/check_offset_restart.py GUI_ROOT
python -B tools/check_tool_restart.py GUI_ROOT
```

All listed checks passed. The panel SHA-256 was `e30a2c0c164c8ce66bf9a9aa48817ea38b7844005794584c013c5b0a0e6277da`. The following offscreen selection also passed 72 tests in 79.17 seconds from the GUI root.

```text
python -B -m pytest -p no:cacheprovider tests/gui/test_manual_states.py tests/gui/test_manual_telemetry.py tests/gui/test_keyboard.py tests/gui/test_main_window.py tests/gui/test_display_contract.py tests/gui/test_poll_failure.py tests/gui/test_absent_setup.py tests/gui/test_active_revision.py tests/gui/test_mdi_frame.py tests/gui/test_log_detail.py tests/gui/test_resume_panel_start.py
```
