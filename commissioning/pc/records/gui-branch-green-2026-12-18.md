# GUI branch verified green on the mill PC — 2026-12-18

Branch `claude/mill-gui-foundation` at `e5fb95f`. LinuxCNC **simulation** only; no
Mesa hardware, no motion on the real machine.

## Result

| suite | before | after |
| --- | --- | --- |
| `tests/` minus `tests/sim` | 1488 passed, **2 failed** | **1493 passed, 0 failed** (+8 subtests) |
| `tools/run_sim_tests.sh` | 52+ passed, **9 failed**, RC=1 | **60 passed, 2 skipped, RC=0** |

Nothing is failing on this machine on either suite.

## What each fix did

* **`c1d6fdd` - the setter cycle's Z top.** The eight tool-setter failures were one
  bug: the cycle was commanded to exactly the Z soft limit and motion refused it.
  Commanding 0.001 in below the limit fixes all eight. The ninth SIM failure,
  `test_program_check_rs274`, went green in the same commit.
* **`7e220d4` - the status ribbon.** `StatusRibbon` went from **1945 x 118** to
  **1759 x 159**: it trades width for height by stacking its readouts. The window's
  minimum is now **1759 x 950**, so on the 1920x1080 panel there is **161 px of width
  headroom and 130 px of height**. Before, the minimum width exceeded the panel by
  25 px and the ribbon's right-hand end could not be reached.
* **`e5fb95f` - six stale SIM expectations.** Once the cycle retracted to -0.0009
  instead of ~0, six tests still asserted the old top: four "back at the top"
  positions and one MDI string carrying `[0.0000]`. They now derive the expected top
  from the INI's `[AXIS_Z] MAX_LIMIT` and the shared margin.

These six could only be found here: they need a running LinuxCNC, which the GUI
thread's machine does not have. Worth remembering for the rest of commissioning -
that is the gap this PC closes, and it is why `tests/sim` is worth running on every
GUI change even when the dev box is green.

## What this does not establish

The measurement path is only proven against the **simulated** setter, which trips a
HAL pin at a fixed Z. It says nothing about real probe repeatability, trigger delay
or overtravel. The GUI remains unvalidated on real hardware, and the probing
checklist items still stand.
