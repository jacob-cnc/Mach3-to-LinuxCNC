# Mill GUI and Conversational Mill deployed on the mill PC — 2026-12-18

Both applications were installed on MillingMachine and run against the LinuxCNC
**simulation**. Nothing touched the 7I95T, no firmware was flashed, no motion was
enabled, and `config/live` was not used.

## What was deployed

| Piece | Where | Commit |
| --- | --- | --- |
| Mill GUI (controller) | `~/mill-gui`, git worktree of this repo on `claude/mill-gui-foundation` | `5bcc5b6` |
| Conversational Mill (programming) | `~/Conversational-Mill` on `claude/project-thread-yn7n9i`, installed per-user by its own `packaging/linux/install.sh` | `980f02a` |

The GUI is a **worktree**, not a second clone, so it shares this repository's object
store. `docs/mill-pc-gui-setup.md` says to clone to `~/mill-gui`; the worktree puts the
code at the same path with one history. `git worktree list` shows both checkouts.

CAM is a **separate repository** — the GUI only vendors a pinned copy of its link
contract (`convmill/VENDORED.md`). CAM's `main` holds documentation only; the code is on
`claude/project-thread-yn7n9i`, which is 4 commits ahead of `claude/project-thread-cp8aeb`
and is the branch `VENDORED.md` names.

## Results

`tools/mill_pc_gui_check.sh`, the project's own commissioning-day check — **all four steps PASS**:

~~~
1 runtime (check_mill_runtime)               PASS
2 offline GUI draws every tab                PASS
3 targeted GUI tests                         PASS (144 passed in 34.47s)
4 SIM profile in LinuxCNC 2.9.10             PASS
~~~

Then a real on-screen run: `linuxcnc config/sim/industry-mill-sim.ini` started the GUI
through `config/sim/display.sh`. The window came up titled **"Industry Mill 3040 — SIM"**
at **1920 × 1080 with no manual resizing**, banner `LINUXCNC SIMULATION · simulation
profile only · no Mesa hardware`, and all eight tabs present (Manual, Run, Edit, Tools,
Offsets, Probing, Diagnostics, Help).

**The live link between the two applications works.** With the GUI running, the mill
published `/run/user/1000/convmill-link/mill.json`, the GUI showed `LINK OK`, and CAM's
status bar read **`inch | tools: tool.tbl (live) | mill connected`** — CAM was connected
and had the controller's tool table live. No INI edit was needed: `~/.local/bin/convmill`
is on `PATH`, which is the GUI's documented fallback, so `[DISPLAY] CONVERSATIONAL_CAM`
is still unset in both `config/sim` and `config/live`.

CAM's own suite: **71 passed, 1 skipped**. `convmill doctor` is green on Python 3.13.5,
PyQt5 5.15.11 / Qt 5.15.15, numpy, ezdxf 1.4.5, pyclipper 1.4.0, engraving fonts, app
data and the link folder.

## Problems found, none of them blocking the simulation

1. **The full GUI test suite cannot pass on a machine where LinuxCNC is installed.**
   `./run_tests.sh` segfaults partway. Root cause: `LiveBackend` accepts a `hal_module=`
   argument, but only **3 of the 21** test files that build a `LiveBackend` pass one. The
   other 18 let `_make_component()` `import hal` for real. On a developer box without
   LinuxCNC that raises `ImportError` and returns `None`, so it is invisible; on this
   machine `hal` imports, a real HAL component named `mill-gui` is created, the second
   one in the same process fails with `duplicate component name`, and some paths segfault
   outright. Measured per file, in isolation: `tests/gui/test_probe_read.py` segfaults on
   its own (rc 139), `tests/backend/test_live_backend.py` 2 failed / 21 passed,
   `tests/gui/test_offset_source.py` 3 failed / 2 passed, `tests/gui/test_log_detail.py`
   1 failed / 3 passed; 73 of the 77 files swept were clean. The fix is test-side only —
   pass a fake `hal_module`, as `test_hal_connection_result.py`, `test_sim_profile.py` and
   `test_diagnostics_tab.py` already do. **The application code is not at fault**, and the
   curated set the commissioning check runs (144 tests) passes.
2. **CAM's `--demo` flag and its whole Examples menu are broken in an installed copy** —
   that is, in exactly the installation `packaging/linux/install.sh` produces, which is the
   documented way to install it here. `convmill/gui/app.py:resource()` resolves paths as
   `convmill/gui/../..`, which is the repository root in a source checkout but
   `site-packages/` once installed, and `pyproject.toml` packages only `convmill*`, so
   `examples/` is never installed. Observed: `Could not open: [Errno 2] No such file or
   directory: '…/site-packages/examples/bracket.json'`. `main_window.open_example()` uses
   the same resolver, so every bundled example is affected, not just `--demo`. Running
   from the source checkout works. Fix direction: ship the examples as package data under
   `convmill/` (and read them with `importlib.resources`), or give `resource()` a checkout
   fallback.
3. **Adaptive clearing runs on the slower Python engine.** No CI wheel was present and
   `cmake` is not installed, so the optional C++ core was not built. `convmill doctor`
   reports this as a warning, which is the documented graceful path. Note the installer's
   message says "no compiler" when `c++` is in fact present and only `cmake` is missing.
4. **`tools/setup_mill_venv.sh` has been fixed twice, differently, on two branches**, and
   the two will collide when they merge. This branch (commit `9388529`) matches the line
   with an anchored regex that does **not** pin apt-listchanges' version; the GUI branch
   (commit `5bcc5b6`, 02:03 PST the same day) matches a fixed string containing `4.8` but
   adds a useful guard that `import debconf` really works. Neither is strictly better: the
   union — version-agnostic pattern plus the import guard — is what should survive.

## Not proven here

The display items stay unsigned: this ran on the **temporary 18.5-inch monitor**, not the
machine's 15.6-inch panel, so "1920 × 1080 at 96 DPI" is not evidence for the real screen.
Window restore across a close/reopen cycle was not exercised, and neither was running a
program to completion. Latency with CAM loaded was not measured, so checklist item
"Latency and GUI poll age compared at idle and with CAM loaded" stays open.

## Follow-up, same day: defects 1 and 4 fixed upstream and verified here

The GUI thread read these notes and fixed both on `claude/mill-gui-foundation`.

**Defect 1** — `badd115` adds a 13-line autouse fixture to `tests/conftest.py` that makes
`import hal` and `import linuxcnc` raise ImportError outside `tests/sim`, so a LiveBackend
built without fakes behaves exactly as on a machine with no LinuxCNC. They could only test
it against a stand-in `hal` on `PYTHONPATH` and asked for a real run on this PC.

Verified here, `tests/backend tests/gui tests/logic` in one process:
**1488 passed, no segfault**, 6 min. The same command segfaulted at 31 % before the fix.
The only failures left are the two known pre-existing ones, both independent of the fix.

A competing fix written here — a `fake_hal()` injected at 40 call sites across 17 files —
was **dropped in favour of theirs**, which is smaller and also protects tests written
later. It survives unpushed as `69d412d` on local branch `claude/mill-gui-hal-module-tests`
in the `~/mill-gui` worktree.

**Defect 4** — `03b6c26` makes `setup_mill_venv.sh` the union recommended above: the
anchored, version-agnostic pattern from commissioning `9388529` plus that branch's
`import debconf` guard. Their note says this branch's copy can take that file verbatim;
**not yet done here.**

**Defects 2 and 3** were passed to the CAM thread.

## New finding: `tests/sim` does not pass on this machine

Unrelated to the hal fix, and never run on this hardware before. A first
`tools/run_sim_tests.sh` against the real LinuxCNC gave `test_sim_integration.py`
**5 failed, 37 passed** before the run was stopped, with probe and limit errors such as
`Joint must be unhomed, jogged into limits, rehomed`, and
`test_program_check_rs274.py` 1 failed / 8 passed. These are the SIM integration tests'
own behaviour on the mill PC and want their own investigation.
