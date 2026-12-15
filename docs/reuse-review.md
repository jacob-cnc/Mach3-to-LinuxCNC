# P4.1 / Mill reuse review

Compared [Industry CAM ff97050](https://github.com/jacob-cnc/Industry-CAM-Engine/tree/ff97050f57cd532e6461fd790b5679ba55b200d2), [prototype ea7aee6](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/ea7aee63042fcc9fa3b6c32d33f34783c779f56e) and [GUI a536b67](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/a536b67). See Claude's [reuse log](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/a536b67/agent-sync/claude-gui.md#reuse-log).

| Source | Disposition and dependencies | Verification |
| --- | --- | --- |
| Industry gui/colors.py | Adopt palette. Module documentation changes only. | Syntax trees match after removing module documentation. |
| Industry gui/edit_tab.py | Adapt four PyQt5 classes in gui/edit/editor_widgets.py. Exclude turning pipeline and viewer. | LineNumberArea and GCodeEditor match. GCodeHighlighter gains Y and J. FindReplaceBar returns the count after replacement. |
| Both gui/unit_state.py | Adapt per window, using PyQt5 signals and machine/units.py. Resolve pending edits before switching. | tests/gui/test_display_contract.py covers both program units, pending edits and invalid lengths. |
| Prototype gui/main_window.py, manual and components | Rebuild with shared PyQt5 widgets and PyQtGraph. Retain dark layout and XYZ fields. Exclude keyboard and screen jogging. | Check tests/gui/test_main_window.py and test_keyboard.py. Verify actual display and focus on target. |
| Prototype machine/factory.py, interface.py, constants.py and both backends | Replace auto-detection and singleton fallback. Keep poll/snapshot pattern with explicit mock or profile-checked LinuxCNC bindings. | tests/backend/test_live_backend.py and test_unavailable_machine.py test attachment failures and command lockout. |
| Prototype dxfclean and requirements.txt | Exclude geometry pipeline, ezdxf and matplotlib from control runtime. | Use [mill dependencies](../runtime/requirements-mill.txt) and [separate CAM](cam/decision.md). |
| Industry launch_gui.sh and display_gui.sh | Discard automatic Mesa discovery and offline fallback. Keep explicit shell launch and Windows offline/SIM picker. | Inspect installed display entry, environment and permissions on target before release. |

Run `python -B tools/check_gui_reuse.py PATH_TO_DONOR_GIT a536b67` from main after fetching both revisions in their respective repositories. The comparison parses source without running donor code. It covers the palette and four classes only. Three deliberate changes to palette, axis pattern and replacement count were detected.

The shell supplies its mode before forwarding extra arguments. At 2905667 a second mode could override the first and abbreviated confirmation was accepted. [Parser patch 6eff936](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/6eff936) rejects duplicate modes, abbreviated options and misplaced confirmation. Seven cases failed before the change. All 13 focused launch and picker tests passed afterward. This is offline argument handling evidence only.

**Rights and release.** The handoff identifies both projects as owner repositories. No top-level license or copying file was found at the pinned Industry revision. Record explicit rights for any third-party distribution of copied code, fonts and bundled dependencies before release. This audit grants no distribution permission. No donor files were added to main.
