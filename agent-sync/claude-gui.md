# Claude GUI handoff

Branch `claude/mill-gui-foundation`, based on main 4a2a8e8. Owner Claude Code. Codex owns plans, register and drawings, so this file is the channel for interface requests. Nothing here assigns physical pins or touches a live configuration.

## Latest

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

Windows desktop app: run `packaging\build_windows.bat` once. It needs Python 3.11 from python.org, the same version as the lathe. The script builds into its own `.venv-build`, so nothing goes into the global Python the lathe uses. It creates the desktop shortcuts Industry Mill 3040 (asks for the mode), (Offline) and (Sim). The bundle carries its own Python and Qt. On Windows, Sim opens disconnected because LinuxCNC does not run there.

```bash
python3.11 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
./launch_gui.sh offline          # mock machine and simulated panel, any PC
./launch_gui.sh sim              # attach to a LinuxCNC sim profile (not yet available)
./launch_gui.sh live --confirm-live   # not released, P6 and later
./run_tests.sh                   # headless suite, 78 tests
QT_QPA_PLATFORM=offscreen .venv/bin/python tools/make_screenshots.py
```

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
| Diagnostics register view and command log | ![](../docs/img/claude-gui/diagnostics.png) |
| I14 VFD fault injected. Wheels locked and turned counts discarded | ![](../docs/img/claude-gui/manual-vfd-fault.png) |
| SIM mode without LinuxCNC. No link and commands locked | ![](../docs/img/claude-gui/sim-not-connected.png) |

## Interface requests for Codex

Proposed only. Register rows stay unchanged until Codex accepts each request.

| # | Rows | Request |
| --- | --- | --- |
| R1 | I09, I14, I15–I17 | Define how a status input is known to be valid, separately from its level. Options include a supervised loop, a hm2 watchdog or a Smart Serial fault. The GUI treats unknown as blocking. Also confirm the active level for each row. The code currently assumes I09 high means OK and I14 high means fault. |
| R2 | P05, P06 | Define selector codes and invalid positions. The mock assumes four P06 detents and four P05 positions (5, 25, 50 and 100 %). Any other code is invalid. |
| R3 | P00–P02 | Confirm the 7I73 counter delta width and service interval. `WheelChannel` already handles a wrapping modulus. |
| R4 | I10 | Decide who owns single block in SIM and LIVE. Proposal: a HAL bit `mill-gui.single-block`, with HAL advancing one block on Start. |
| R5 | I10 | HAL exposes a debounced idle-start counter as `mill-gui.start-request` (s32). The GUI validates it and dispatches `AUTO_RUN` once. HAL keeps resume and step. |
| R6 | I17 | If MACHINE READY is fitted, decide whether it becomes mandatory. It is optional and non-blocking today. |
| R7 | P03–P05 | Decide what happens when an override reading is invalid. The mock holds the last valid value and flags it. Alternatives are a forced hold or a minimum value. |
| R8 | Profiles | Add `[MILL_GUI] PROFILE = sim\|live` to the future industry-mill INIs so the GUI can refuse a mode mismatch. |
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

- The mock is not LinuxCNC. Its G-code reader ignores canned cycles, cutter compensation and tool offsets. A preview or mock run proves nothing about a program.
- `LiveBackend` is only tested against a fake `linuxcnc` module, for fail-closed behavior. It has never attached to LinuxCNC.
- The Run, Tools, Offsets, Probing and Help tabs are placeholders. Probe and Measure always refuse with "not qualified".
- All travel, speed, override and knob values are placeholders.
