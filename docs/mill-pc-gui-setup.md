# Mill GUI on the mill PC: commissioning-day steps

What to do for the **mill GUI** once the PC itself is built with Codex's
[commissioning/pc](../commissioning/pc/README.md) guide on main (Debian 13, LinuxCNC
2.9.10, RT tuning). The steps below stay offline and in SIM. Nothing here talks to
the Mesa card or the machine, and nothing changes `config/live`. LIVE is not
released (P6+).

Run everything as the normal user, never root: LinuxCNC refuses to run as root.

## 1. Get the GUI code

The GUI lives on the `claude/mill-gui-foundation` branch, not on `main`.

~~~sh
git clone -b claude/mill-gui-foundation https://github.com/jacob-cnc/Mach3-to-LinuxCNC.git ~/mill-gui
cd ~/mill-gui
git log -1 --format='%h %cd'      # record this commit in the checklist
~~~

## 2. Fonts and environments

~~~sh
sudo apt install -y fonts-jetbrains-mono fonts-inter
tools/setup_mill_venv.sh            # .venv-mill: numpy, pyqtgraph over Debian's PyQt5 and LinuxCNC
tools/setup_mill_venv.sh --test     # .venv-mill-test: adds pytest for step 3
~~~

`setup_mill_venv.sh` ends by running `tools/check_mill_runtime.py`. It must report
Debian 13, Python 3.13, LinuxCNC 2.9.10 and PyQt5 5.15.11.

## 3. One-command check

~~~sh
tools/mill_pc_gui_check.sh
~~~

| Step | What it proves |
| --- | --- |
| 1 runtime | Versions match `tools/check_mill_runtime.py` |
| 2 offline | The GUI starts on its mock and draws every tab; the pictures are in the printed folder |
| 3 tests | About 145 targeted offscreen tests on this PC's own Qt and fonts: screen fit, Edit, Run from line, tool tags, cycles, pattern subroutines, CAM link |
| 4 SIM | `config/sim` loads in the installed LinuxCNC, reaches E-stop, and is stopped again (headless) |

It prints PASS, FAIL or SKIP for each step and exits non-zero on any FAIL. Record the
output in the checklist.

## 4. Menu entries and first launch on the screen

~~~sh
tools/install_mill_launchers.sh     # "Industry Mill 3040 (SIM)" and "(offline)"; --remove undoes it
~~~

Start **Industry Mill 3040 (SIM)** from the menu. LinuxCNC opens the GUI through
`config/sim/display.sh`. Check the following and record it:

- The window fills the 15.6-inch 1920 × 1080 screen at 96 DPI without manual
  resizing.
- E-stop reset, Machine on and Home all work. Every axis homes to +.
- Open `examples/demo_pocket_outline.ngc` in Edit, Check it, Load it, press Start,
  and watch it run to the end.
- Close the window and reopen it from the menu. It restores at the same size.

## 5. Conversational Mill on the same PC

Install CAM per user with the CAM repository's `packaging/linux/install.sh`
(Conversational-Mill, branch `claude/project-thread-yn7n9i`). It puts `convmill` in
`~/.local/bin`, and `convmill doctor` checks its runtime.

The mill's **Conversational** button (Edit tab) finds CAM in this order:

1. INI `[DISPLAY] CONVERSATIONAL_CAM`, e.g. `/home/<user>/.local/bin/convmill --from-mill`.
2. A program located once with the button's file dialog (remembered).
3. `convmill --from-mill` when `~/.local/bin` is on PATH. Debian adds it at login
   once the folder exists, so log out and in after installing.

Leave the INI key unset until CAM is installed (Codex, Q9 launcher review). To prove
the link:

1. Start the mill in SIM and press **Conversational**. CAM opens and shows
   "connected", and its tool list is the mill's table.
2. Generate the bracket example in CAM and use **Send to Edit**. The mill asks
   first; answer Open. The program appears in Edit and is **not** loaded.
3. Send again with an unsaved change in Edit. You get "unsaved_edit", and your text
   is kept.

## 6. Latency with the GUI and CAM

As the PC checklist asks, compare latency and the GUI poll age (Diagnostics tab)
idle against CAM generating a large program. Record both.

## Not today

- LIVE mode and `config/live`: these wait on the Mesa card, the survey answers and
  Codex's live review (R24 asks for the homing and limit margins).
- The full GUI test suite and the full SIM suite are milestone runs. `run_tests.sh`
  and `tools/run_sim_tests.sh` are there when needed.
