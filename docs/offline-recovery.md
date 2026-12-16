# Offline recovery and incident guide

**Scope.** Rehearse source retrieval and Windows mock tests in disposable directories. No machine operation, LinuxCNC profile installation or hardware release. The [target runtime](../runtime/README.md) uses system Qt and LinuxCNC on Debian. Never install the Windows wheel set on the controller.

See [MVP 79 source recovery](release-inventory.md#mvp-79-source-recovery) for the Review J package hashes, clean restore and offline checks.


## Cold editor restart 238

[Selected serial log](../runtime/bookworm-238.txt) from a network-disabled Debian 12.15 guest using LinuxCNC 2.9.6 and the [test-only change](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/a243469a22b5af73855c54f1f9f762cba0804d85) on 42b2784. In a disposable SIM environment with the project test venv prepared, the selected case ran with

~~~sh
MILL_SIM_RESTART=1 QT_QPA_PLATFORM=offscreen tools/run_sim_tests.sh -s -k "test_cold_tool_offset_restart and editor"
~~~

The first controller launched with T1 only. The offscreen Tools and Offsets tabs saved T4, T5 and inactive G55. A second controller and Python process opened the same profile in E-stop with G54 still active. Both tool entries retained their full precision and comments. The displayed table switched between inch and metric formatting. G55 editor values remained XYZ (1.5, -0.25, 0.125) in canonical inches through the unit change.

No command appeared in the second backend log. Both tool.tbl and sim.var matched their first shutdown hashes at restart and final shutdown. One case passed in 97.30 seconds. This covers a clean controller restart with programmatic widget edits. It does not exercise abrupt power loss, physical hardware or the Windows mock.

## Integrated restore 150

Local Mill-review-150 combines main 8228b26 with adopted GUI a09a121. Reviews 146 and 149 appear in the queue only. Rebuild with `python -B tools/integration_archive.py 8228b26 a09a121 ../Mill-review-150` in a new destination. The combined tree is 4a73b1d3727c9c305f6466ff0145b786d6003061. Mill-review.zip SHA-256 is 788a67deb148a18e14c7aea877ae21ed113b2b2d0d03c7549c79c3cada15e2ef.

Use a fresh destination and activate the [Windows mock environment](../runtime/windows-mock.lock) before the rehearsal. The mock shift imports pytest through tests/conftest.py. System Python lacked pytest here.

~~~powershell
$src = "../Mill-review-150"
$dst = "../Restored-150"
$key = "ca93a1d2e438a0689f3d6dbf6d2d555dee59217f9a35430315432a1a46696379"
if ((Get-FileHash "$src/restore.pyz").Hash -ne "5876f42a12f10e8bb3e366ee6f339dffc0ec1318cae0b63881f8d45eb867d3df") { throw "Unexpected restore tool" }
python -B "$src/restore.pyz" "$src/review.json" "$src/Mill-review.zip" $dst --sha256 $key
if ($LASTEXITCODE) { throw "Restore failed" }
python -B "$dst/docs/hardware/schematics/qet/check.py"
if ($LASTEXITCODE) { throw "Drawing mismatch" }
python -B "$dst/tools/check_mock_shift.py" $dst --restart --fault --single-block
if ($LASTEXITCODE) { throw "Mock rehearsal failed" }
python -B tools/check_restore.py "$src/review.json" $dst --sha256 $key
~~~

The Windows restore matched all 902 files before and after the rehearsal. The fault and single-block mock shift matched 228 restart samples each for G20 and G21. Diagnostics, probe units, tools and offsets, and wheel status passed 24 focused offscreen tests. The drawing check matched 16 folios, 274 symbols, 96 conductors and 68 open paths against the legend and lookup data. This is source recovery on one host. Installed firmware, LinuxCNC startup on this revision and physical release remain open.

## Integrated restore 134

Local Mill-review-134 combines main f483a4f with adopted GUI 0555ac8. From a trusted current main checkout with the archive folder beside it, verify restore.pyz against SHA-256 b9933c8934ae44a82aeb794a1b31cb4a056dda5bd8e5ebefce3512f117baacfb before executing it. The ZIP digest is 8cf00bf859ee441424a2eb33b5fc36903d62572bdd47c9115a59de97877cd29d. Choose a fresh destination. The last command uses the updated checker in the checkout, since the archived checker predates integrated rechecks.

~~~powershell
$src = "../Mill-review-134"
$dst = "../Restored-134"
$key = "5c7d4457832f1b835b1be01568742374cf02ff4fd2ecd5651c6acec41f6f199e"
if ((Get-FileHash "$src/restore.pyz").Hash -ne "b9933c8934ae44a82aeb794a1b31cb4a056dda5bd8e5ebefce3512f117baacfb") { throw "Unexpected restore tool" }
python -B "$src/restore.pyz" "$src/review.json" "$src/Mill-review.zip" $dst --sha256 $key
if ($LASTEXITCODE) { throw "Restore failed" }
python -B "$dst/docs/hardware/schematics/qet/check.py"
if ($LASTEXITCODE) { throw "Drawing mismatch" }
python -B "$dst/tools/check_mock_shift.py" $dst --restart --fault --single-block
if ($LASTEXITCODE) { throw "Mock rehearsal failed" }
python -B tools/check_restore.py "$src/review.json" $dst --sha256 $key
~~~

Use the Windows mock Python environment. All 888 files matched before and after rehearsal. Each unit mode reproduced 228 samples after restart. The drawing check covered 16 folios, 274 symbols and 96 conductors with 68 open paths. This exercises source recovery only. Firmware, private machine state and target installation remain open.

## Operator handoff

- At session start, identify the displayed mode, job revision and units. For practice, use only the explicit offline selection. If the mode is unclear, end the session and report it. A preview, simulated position or saved file gives no evidence of machine state.
- Before an offline rehearsal, compare the selected program with the [reviewed copy](program-handoff.md), recorded setup and tool list. Keep the exported, edited and reconciled files separate. Both pumps remain manual. If a measuring device is absent, leave its qualification open.
- If the display fails, readings go stale, the connection drops or a command times out, assume the result is unknown. Follow the site's approved stop and escalation procedure. Do not replay the request, acknowledge a stale tool prompt or infer that a closed window stopped the controller.
- Record time, mode, software revision, last confirmed state, fault message, job digest, request ID, action and result. Preserve the log before closing the display if available. Keep setup data and screenshots private. Escalate to the owner and responsible maintainer.
- After recovery, require independent confirmation of controller and setup state. Reconcile the actual tool, offsets and job identity. Discard prior checks. Review any proposed restart separately. A restored display alone is insufficient authority to resume.

## Diagnostics status history

[Proposal 89](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/3b2c6ab7afc496ec08b99b9861098291b4749755) adds Mesa link transitions and following error to this history. In each status event, `following` describes the current display poll and `previous_following` describes the preceding poll in the same mode. Each includes the sequence, snapshot timestamp and XYZ arrays `current_in` and `peak_in` in machine inches. Null means unavailable. For a live Mesa trip, examine the previous sample. The trip itself has no current reading. Recovery cannot reuse a sample from before the outage.

These display samples can miss events between polls. Changes to error alone do not add history rows. The controller high mark may predate the incident. Keep the original log for context and avoid inferring fault cause from two samples.

[Proposal 81](gui-integration.md#proposal-81-for-claude) adds status history to **Diagnostics → Save log**. The Windows 79 preview predates this change. When the display is available and the machine state has been independently resolved, save before closing. Retain the JSON file under `~/Industry Mill Logs` privately. An abrupt exit loses unsaved history. Opening a new window starts a new display session.

1. Compare `display_session` before combining records. Repeated exports from the same session overlap. Keep the originals and avoid counting repeated requests twice.
2. Read `missing_rows` for command or controller message loss and `discarded_status_changes` for older status entries omitted from the 512-entry history. Missing fields in an older export mean unknown coverage.
3. Read `status_changes` in array order. The first sample and subsequent changes in mode, link, freshness, reported reason, power or program state are retained. An entry with `after_rows` equal to 3 was observed after the first three displayed rows. It may precede a message from that same poll. This gives display order only.
4. Compare `observed_utc` with the local export offset and log times. The sequence number can repeat on a lost or delayed poll. Power and program state are null while disconnected or stale. Treat the reported reason as display context. Neither the clock nor the log proves when a physical event occurred or whether a command completed.

## P8.5 restart evidence

From main with the offline GUI dependencies and a trusted export of review tree `2cfac493cb5fa1832e82f2feba3b02f6332c9e50` (06cd0a2 plus 77–81), run the following. The history option requires proposal 81. Earlier GUI snapshots can run the original window check without that option.

~~~text
python -B tools/check_window_restart.py GUI_ROOT --history
python -B tools/check_offset_restart.py GUI_ROOT
python -B tools/check_tool_restart.py GUI_ROOT
~~~

Windows passed both fresh-process window sequences. Each first process moved the editor split to about 63%, wrote a temporary draft, exported a log, added an unsaved message, selected metric, loaded a mock file and seeded a synthetic approval marker. One process closed normally. The other exited without Qt or Python cleanup after processing the layout event. The checks use temporary Qt settings and private test directories.

- The split was restored within two percentage points. Only editorPercent was stored in the layout file. Both new windows started in inches without draft, selected job, approval or command replay, even though the staged program still existed.
- The previous JSON remained byte-identical. A new display session showed only the freshly injected Y limit message. The unsaved message was absent. This tests explicit export and session separation. There is no automatic crash journal.
- Six offset scenarios passed, including missing, duplicated and incomplete records. Four tool edit scenarios retained exact dimensions and comments across process restarts after simulated acknowledgement or timeout.

These offline checks use mock status and fixture files. Do not infer what a real controller did during an outage from the new display session.

### LinuxCNC SIM restart 115

On December 16 the [restart test](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/8a5a483bb4b5792117871505058ab77825524211/tests/sim/test_cold_restart.py) passed in an isolated Debian 13 guest running LinuxCNC 2.9.4. The [serial transcript](sim-restart-115.txt) records separate launcher and backend process IDs, readback and file hashes. The first session started with only T1 and no parameter file. It wrote T4, T5 and an inactive G55 using the SIM backend, then shut down cleanly. A new controller and backend opened the same disposable profile without sending any backend command in the read session.

| Record | Readback after restart |
|---|---|
| T1 | Original length, diameter and comment unchanged |
| T4 | 12.3456 mm length converted to inches, 0.25 inch diameter, comment “metric entry” |
| T5 | −1.23456789012345 inch length, 0.0625 inch diameter, comment “negative” |
| G55 | XYZ (1.5, −0.25, 0.125) inches in saved data. G54 remained active. |
| Startup | E-stop, homing incomplete, no prior backend commands |

The first shutdown, second startup and second shutdown hashes matched for both tool.tbl and sim.var. To repeat on a dedicated SIM host with the trial checkout, run `MILL_SIM_RESTART=1 bash tools/run_sim_tests.sh -s -k test_cold_tool_offset_restart` as a normal user with the test environment configured.

This covers clean controller restart. [Window recovery](gui-integration.md#review-110-start-pose) separately covered display faults while the controller stayed up. [Command history](cam/gates-112.txt) covered interpreter refusal after a command was accepted. No power-loss, filesystem corruption or physical machine recovery was tested.

## Maintainer rehearsal

Use ordinary extracted files. The verifier rejects regular files with multiple hard links, even if their digests match. An edit through one name can change a backup through another. If a check reports a hard link, leave the original untouched and extract into a fresh directory. A clean check cannot establish independent storage media.

Start with trusted full commit IDs, an independently retained [inventory](release-inventory.md) and separate main and GUI archives. Record the original environment and keep both backup copies untouched. Never combine the GUI branch's older documentation with current drawings. Use an unmodified trusted checkout for the verification commands. If a check fails, stop the rehearsal, retain the evidence and investigate before continuing.

On Windows, run from the checkout root with a fresh PowerShell session. Set RESTORE_INPUT to the folder containing inventory.json, main.zip, gui.zip and a wheels directory. Verify the inventory digest against the independently retained value first. For the rehearsal environment, use x64 CPython 3.11.9. Prepare the wheel cache on a connected test workstation if needed.

~~~powershell
if (-not $env:RESTORE_INPUT) { throw 'Set RESTORE_INPUT to the rehearsal input folder' }
$src = (Resolve-Path -LiteralPath $env:RESTORE_INPUT -ErrorAction Stop).Path
$lock = (Resolve-Path runtime/windows-mock.lock).Path
# Skip this download if using a prepared cache.
py -3.11 -m pip download --only-binary=:all: --require-hashes -r $lock -d "$src/wheels"
~~~

With the cache prepared, the following steps need no package index. Use trusted archives only. Keep test output and the environment outside the two source directories. Confirm the file check before running code from either tree.

~~~powershell
$dst = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
$digest = Read-Host 'Independently retained inventory SHA-256'
py -3.11 -B tools/restore_sources.py "$src/inventory.json" "$src/main.zip" "$src/gui.zip" $dst --sha256 $digest
if ($LASTEXITCODE) { throw 'Restore verification failed' }
py -3.11 -m venv "$dst/env"
if ($LASTEXITCODE) { throw 'Environment creation failed' }
$python = "$dst/env/Scripts/python.exe"
& $python -m pip install --no-index --find-links "$src/wheels" --only-binary=:all: --require-hashes -r $lock
if ($LASTEXITCODE) { throw 'Package installation failed' }
& $python -m pip check
if ($LASTEXITCODE) { throw 'Package check failed' }
~~~

The restore tool checks the inventory digest and both ZIPs before creating a fresh destination. It copies only inventory files, applies Git file modes on POSIX and verifies both restored trees. On error preserve any partial evidence and retry with a new destination. Windows results cannot establish Linux permissions. For a controller recovery, verify the target independently against the approved deployment record, including ownership and modes.

~~~powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:PYTEST_QT_API = 'pyqt5'
$env:PYTHONNOUSERSITE = '1'
& $python -B -m unittest discover -s "$dst/main/tools"
if ($LASTEXITCODE) { throw 'Main tests failed' }
& $python -B "$dst/main/tools/check_diagnostics.py" "$dst/gui"
if ($LASTEXITCODE) { throw 'Diagnostics failed' }
& $python -B "$dst/main/tools/check_sim_contract.py" "$dst/gui" --shared-limits
if ($LASTEXITCODE) { throw 'Static profile check failed' }
$expected = Read-Host 'Reviewed offline test count for this GUI revision'
& $python -B tools/trace_offline.py "$dst/gui" "$dst/trace" --independent
if ($LASTEXITCODE) { throw 'GUI collection or execution failed' }
& $python -B tools/check_offline_trace.py "$dst/trace" $expected --independent
if ($LASTEXITCODE) { throw 'GUI evidence incomplete' }
& $python -B "$dst/main/tools/check_restore.py" "$src/inventory.json" "$dst/main" "$dst/gui"
if ($LASTEXITCODE) { throw 'Source files changed during rehearsal' }
~~~

## Static SIM comparison

For the shared switch profile on 8905d4e and its descendants, use the shared limit option above. For an older profile without that design, omit the option and document the earlier baseline. The profile check parses the backend source without importing it. It compares the GUI pin names, types and directions and the exact HAL endpoint sets with the reviewed interface. The shared limit option also checks switch destinations, function order and the homing sequence. Check any differences against the signal register and proposed interface changes before accepting a new baseline. A match cannot establish runtime linkage, HAL signal types or physical wiring. In SIM compare the diagnostics table with independent HAL inspection.

## Rollback boundaries

Compare the restored counts and exceptions with the exact revision's baseline. Preserve command output and report any discrepancy, unexpected access or missing dependency. Keep the previous accepted installation intact. The owner must identify a known-good version and authorize a rollback window. Without an accepted version, record the gap and keep release pending.

Before any later target release, the maintainer must separately reconcile private [survey and backup records](hardware/survey.md), actual machine configuration, controller packages, offsets, tools and calibration. Use the [change-specific retest matrix](release-inventory.md#p103-change-ownership-and-retest). Record a named reviewer and owner decision. No legacy installation on the development PC is a recovery baseline.

## Windows rehearsal evidence

### Published GUI through proposal 29

Windows CPython 3.11.9 restored main aeaea1f and GUI 3d4ec76 to a new folder. Two locally generated inventories matched SHA-256 `f4a398854cf1e180b51b14f33ee5abf8d96ba897414403d86aa85c741e53554f`. This tests reproducibility. A real recovery still requires an independently retained digest. The isolated environment installed the locked wheels from cache and passed pip check.

Main passed 134 tests with one skip. Seven diagnostics tests passed and the static shared-limit profile check matched 25 GUI declarations and 221 unique net pins. The traced offline GUI suite passed 912 tests in 554.38 seconds with a clean exit. All phases passed in the order of a separate collection of 912 IDs. The post-run verification matched all 503 main and 461 GUI files. This baseline predates proposals 30–39 and excludes native SIM, Linux permissions and private machine data.

**Offline only.** The older fixtures below predate [interpreter isolation](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/d69de5b). Never run their interpreter checks alongside LinuxCNC. They can truncate the controller's shared tool mapping.

### Recovery of 29 pending proposals

Use a disposable clone at [main 04f01df](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/04f01df) with the [review queue](gui-integration.md) objects fetched. The local fixture gives the replayed tree a commit ID for the two-archive tools. It has no branch and confers no adoption or release status. Run in a fresh PowerShell session and close it afterward to discard the temporary Git identity.

~~~powershell
$main = '04f01df3a26a68889690f33ae36a849dcc2322f2'
if ((git rev-parse HEAD) -ne $main) { throw 'Wrong main revision' }
python -B tools/replay_gui.py
if ($LASTEXITCODE) { throw 'Review queue failed' }
$tree = '5dc74c2fee1d61a491a2aeed7c2aec48e5297e05'
$env:GIT_AUTHOR_DATE = $env:GIT_COMMITTER_DATE = '1797383611 +0000'
$env:GIT_AUTHOR_NAME = $env:GIT_COMMITTER_NAME = 'Codex'
$env:GIT_AUTHOR_EMAIL = $env:GIT_COMMITTER_EMAIL = 'codex@localhost'
$gui = git -c commit.gpgSign=false commit-tree $tree -p 51a0c0888014415cf83915b3a4445bd0cd47082a -m "Offline recovery fixture for $main"
if ($gui -ne '19a0089235cec67cd415a4a288997a87abec8634') { throw 'Wrong fixture' }
~~~

Keep these two revisions in place of the sample IDs in the [archive procedure](release-inventory.md#reproduce-the-inventory). Two inventories of the same ZIP pair produced SHA-256 `3e5dfe2300ae3e33aa35d5c827fcfc8bdd018e02dd3de63d02e8aaf3d31a776e`. The restore matched 496 main and 460 GUI files. Independent queue replay matched every GUI file. Python 3.11.9 installed all 13 locked wheels offline, matched the pins and passed pip check.

Main passed 115 tests with one platform skip. Six diagnostics, four tool restart scenarios with warning checks enabled, static shared-limit checks and Bash syntax checks on five scripts passed. These results cover local Windows recovery only. Independent backup media, native SIM and controller recovery remain open.

The restored GUI passed all 911 tests in `tests/logic`, `tests/backend` and `tests/gui` in 553.79 seconds. After pytest exited successfully, `check_restore.py` again matched all 496 main and 460 GUI files. The inventory digest was unchanged. This is the pre-isolation fixture, distinct from the newer queue on d69de5b.

### Published branch rehearsal

For [main d2ffd95](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/d2ffd95) and [GUI f40797b](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/f40797b), the generated inventory SHA-256 was `bd2bbb4d918e96ca9f8ef1fc86f1feba1beb5a42b0e34056d35b8ce5c2afbabd`. Both extracted trees matched (466 main and 430 GUI files). The fresh Python 3.11.9 environment installed 13 hash-checked packages from the offline cache and passed pip check. This was a local rehearsal using a newly generated digest, without an independently held backup.

On that main revision, applying the GUI long-path workaround before main tests made Git reject the temporary index. Both source trees still matched after failure. Running main with ordinary temporary paths passed 70 tests with one platform skip. Four diagnostic tests passed. The shared limit audit passed with 19 modules, 221 pins and 25 GUI declarations. The guide now limits the workaround to pytest and restores all three environment variables on exit. The updated replay tool also handles extended drive paths after verifying directory identity.

The restored f40797b GUI passed all 751 Windows logic, backend and offscreen GUI tests in 486.97 seconds. After testing, all 466 main and 430 GUI files still matched their inventory. Rebuilding the inventory from the same commits and archives produced the same SHA-256. This check excludes the pending review patches and LinuxCNC simulation.

### Earlier baseline

The [main archive](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/64a55de) restored 407 files and the [GUI archive](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/a536b67) restored 390. A second extraction passed the strict directory check. The [Windows lock](../runtime/windows-mock.lock) records SHA-256 values from the 13 downloaded wheels. It reproduces those artifacts and does not independently certify their origin.

A clean virtual environment installed from the local cache with package indexes disabled. Its freeze matched the original 13 pins. Main passed 25 tests and the GUI logic suite passed 194. The unmodified restored GUI and backend suites passed another 244 in 437.58 seconds, for 438 offline GUI-branch passes across the two invocations. This excludes review patches and SIM tests. A second environment installed with hash enforcement and passed pip check, the 25 restored main tests, four offscreen diagnostic checks, repository pin checks and static review of 19 SIM modules and 191 unique net pins. This exercise used a local cache and separate extractions on one host. It did not test independent storage media, controller restoration or LinuxCNC execution.

## Bookworm controller restart 212

[Trial 212](../runtime/bookworm-212.txt) repeated [115](#linuxcnc-sim-restart-115) on a clean Debian 12.15 guest with configured LinuxCNC 2.9.6. Use GUI e10dd62 plus only [the opt-in restart file from 8a5a483](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/8a5a483/tests/sim/test_cold_restart.py) and the test command in 115. The file is absent from unmodified e10dd62.

The write and read sessions used different controller and backend processes. The second session opened in E-stop with G54 active, no prior commands and homing incomplete. It read back T1, the metric T4 entry, negative T5 entry and inactive G55 XYZ of (1.5, -0.25, 0.125) inches. Both tool.tbl and sim.var matched their first shutdown hashes at the second startup and shutdown. This covers a clean restart in the same disposable filesystem. Power loss and physical recovery remain untested.
