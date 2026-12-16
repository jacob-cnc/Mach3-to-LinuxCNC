# P4 software review and binding map

## Simulation acceptance 202

These results span recorded revisions. They do not qualify a release build or physical configuration.

| Requirement | Observation |
|---|---|
| Startup and shutdown | [Restored startup 190](manifest-190.md) opened in E-stop. [Shift 187](measurement-record.md#p91-interrupted-sim-shift-187) covered homing, setup, interruption, resume and Machine Off. [Restart 115](sim-restart-115.txt) tested a new controller session. |
| Invalid selection, feed hold, abort and signal links | [Panel 113](sim-panel-113.txt) passed cases 02, 04, 07, 10, 16, 20 and 29. An intermediate endpoint trial failed. The subsequent four-case run passed with display checks enabled. Case 29 inspected GUI-attached pins and writers. |
| Delayed GUI polling | [Trial 202](sim-stale-202.txt) on 34df011 withheld polling for 0.7 s. The G21 request was logged as stale. Fresh polls for one second stayed at rest in G20. Manual mode was observed on either side. A deliberate retry changed to G21 and cleanup restored G20. No physical link was involved. |
| Straight moves and units | Case 16 compared G53 (1, 0.5, −0.5) inches with (25.4, 12.7, −12.7) mm in both display units and coordinate frames. |
| Arc, pocket and tool length | [Plate comparison](cam/README.md#p92-preview-and-interpreter) checked 48 XY arcs. [Four edited cycles](cam/README.md#full-controller-cycles-184) include two pocket levels and T1 → T2 → T1. [Setter 160](sim-combined-160.txt) covers simulated length measurement. |

Each archived edit2.ngc digest matched its cycle 184 log. From the final XY commands, G54 (3, 3, −2) inches and T1 length +1 inch, expected machine X is 3 + 0 and Y is 3 − 1.0625 = 1.9375. Metric Y is −26.9875 mm before applying G54. Z is −2 + 1 + 0.196850 = −0.803150 inch for G20 and −2 + 1 + 5/25.4 ≈ −0.8031496063 inch for G21. The largest difference from logged machine XYZ was below 1e−12 inch. This numerical comparison cannot establish physical accuracy or intermediate tracking.

Reviewed by Codex on 2026-12-16 UTC. Main baseline [7cebcfc](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/7cebcfc), adopted GUI [6cf42d6](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/6cf42d6). This review covers the individual software tasks in the [plan](../PROJECT_PLAN.md#p4-specify-and-simulate-the-mill-configuration). P4 acceptance remains open. The [subsequent adoption](gui-integration.md) at 96fcca6 preserves both INIs and HAL files. Claude reports 426 offline and four SIM passes. The checks below remain pinned to the earlier baseline.

## P41

The [reuse audit](reuse-review.md) compares prototype ea7aee6 and Industry CAM ff97050, records each adopted, adapted and excluded subsystem and identifies Python and Qt dependencies. The adopted [launcher](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/6cf42d6/launch_gui.sh) requires an explicit mode and isolated interpreter. Distribution rights and target installation remain separate.

## P42

The [architecture](../PROJECT_PLAN.md#codebase-architecture), [signal dictionary](hardware/io-register.md), [manual state table](manual-states.md) and [backend interface](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/6cf42d6/machine/interface.py) define the command boundary. XYZ map to joints 0, 1, 2. Z homes first, then X and Y together. In both INIs the final positions are 15.5, 11.5 and 0 inches respectively. Positive limit and home share I01, I03 and I05. Negative travel protection remains unresolved. These are candidate values.

## P43

Paths below are relative to each profile directory in the GUI checkout. The [factory](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/6cf42d6/machine/factory.py) selects the mock only for Offline. The controller adapter checks the running INI profile on attachment. An unavailable or mismatched session stays disconnected.

| Mode | Entry and bindings | Tool and position data |
| --- | --- | --- |
| Offline | launch_gui.sh offline or explicit desktop Offline. No controller INI or HAL | In-memory T1 placeholder, offsets and axes. 6cf42d6 homes at zero. At 96fcca6 the operator factory uses the SIM endpoints |
| [SIM](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/6cf42d6/config/sim) | industry-mill-sim.ini invokes display.sh and launch_gui.sh sim. Headless tests use the stop-file loop instead | config/sim/tool.tbl and sim.var. Simulated panel and both probe inputs |
| [LIVE candidate](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/6cf42d6/config/live) | industry-mill-live.ini declares dummy display and unapproved_mill_profile driver. No commissioned launcher. Source GUI requires explicit Live confirmation | config/live/tool.tbl and live.var. Panel absent, both probes disabled. No release |

HAL load order matters. SIM loads industry-mill-sim.hal, mill-panel-sim.hal, probe-sim.hal, limits-sim.hal and sim-inputs.hal. The candidate loads hm2-7i95t.hal, ../sim/mill-panel-sim.hal and no-panel.hal. Only the shared panel logic crosses directories. Keep the tool tables, generated parameter files and interpreter homes separate. The [isolated monitor trial](hardware/linear-scales.md#driver-free-integration-trial) is outside both startup paths.

## P44

The adopted GUI passed the offline unit exercises below. Each G20 and G21 fixture ran with both display settings. The display contract toggled units five times each way without issuing a command or mutating literal MDI text, position, offsets, tool data or interpreter units. The additional three exercises checked circles, projected linear paths and feed overrides. Native SIM and machine display verification remain separate.

## P45

The SIM contract audit found 20 modules, 228 unique net pins, 25 GUI declarations, shared positive switches and 21 wheel lookup entries. The GUI tests cover missing links, conflicting writers, wrong profiles, unavailable commands, link loss and poll exceptions. These checks cannot prove the installed firmware or physical wiring.

## Reproduction and open gates

Use the pinned GUI export in a trusted Windows offline environment with Qt. From the GUI root the following selection passed 36 tests.

~~~sh
python -B -m pytest -p no:cacheprovider -q tests/logic/test_hal_lint.py tests/backend/test_unavailable_machine.py tests/gui/test_display_contract.py tests/gui/test_launch_contract.py
~~~

From main with GUI_ROOT pointing to that export, run the following.

~~~sh
python -B tools/check_sim_contract.py GUI_ROOT --shared-limits --wheels
python -B tools/check_run_units.py GUI_ROOT --circles -v
~~~

- P4.6 has a [workflow recommendation](cam/decision.md). The [third trial](cam/README.md#pycam-scripted-comparison) includes four scripted PyCAM exports. Stock import failed.
- P4.7 follow-up on December 16. [Trial 111](gui-integration.md#trial-111-portable-runner) checked the four exact LF revisions. [Trial 112](program-handoff.md#full-sim-cycles-112) ran both unit systems through completion and checked unsupported commands.
- P4.8 passed [commissioning GUI acceptance in simulation](software-interface.md#controller-sim-acceptance-on-16-december-2026), including [display recovery](gui-integration.md#review-110-start-pose) and [command log verification](cam/gates-112.txt). Installed panel behavior remains a P5 check.
- [Claude reports](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/6cf42d6/agent-sync/claude-gui.md) 60 SIM passes at 414f96d and 10 targeted SIM passes after adoption. This review did not rerun LinuxCNC.
