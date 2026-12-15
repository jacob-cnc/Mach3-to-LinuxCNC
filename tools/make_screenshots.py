"""Regenerate docs/img/claude-gui/*.png headless (offline mock only).

    QT_QPA_PLATFORM=offscreen python tools/make_screenshots.py
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_FONT_DPI", "96")          # the lathe screen DPI

from PyQt5.QtWidgets import QApplication  # noqa: E402

from gui.main_window import MainWindow, apply_theme  # noqa: E402
from gui.screenshot import run_demo, settle  # noqa: E402
from machine.factory import create_backend  # noqa: E402
from machine.units import DisplayUnits  # noqa: E402

OUT = os.path.join(ROOT, "docs", "img", "claude-gui")


def shot(win, name, tab="Manual"):
    for i in range(win.tabs.count()):
        if win.tabs.tabText(i) == tab:
            win.tabs.setCurrentIndex(i)
    settle(win, 0.15)
    path = os.path.join(OUT, name)
    win.grab().save(path)
    print(path)


def main():
    os.makedirs(OUT, exist_ok=True)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    apply_theme(app)
    win = MainWindow(create_backend("offline"), start_timer=False)
    win.resize(1920, 1080)
    win.show()
    run_demo(win)
    assert (win.width(), win.height()) == (1920, 1080), win.size()   # fits the lathe screen
    shot(win, "manual-inch.png")
    win.units.set_units(DisplayUnits.MM)
    shot(win, "manual-metric.png")
    win.units.set_units(DisplayUnits.INCH)
    shot(win, "edit-preview.png", "Edit")
    # Validated start from the simulated panel, then a feed hold.
    b = win.backend
    b.panel_buttons(start=True)
    settle(win, 0.15)
    b.panel_buttons(start=False)
    settle(win, 2.5)
    b.panel_buttons(pause=True)
    settle(win, 0.15)
    b.panel_buttons(pause=False)
    settle(win, 0.3)
    shot(win, "manual-feed-hold.png")
    shot(win, "run-feed-hold.png", "Run")
    shot(win, "diagnostics.png", "Diagnostics")
    b.abort()
    settle(win, 0.3)
    from machine.interface import ToolEntry
    for t in (ToolEntry(2, 1.625, 0.125, "1/8 in 2-flute carbide"),
              ToolEntry(3, 1.95, 0.0625, "1/16 in ball end"),
              ToolEntry(5, 2.2, 0.118, "3 mm drill")):
        b.set_tool(t)
    b.change_tool(2)
    win.tools.spin_number.setValue(2)
    shot(win, "tool-change-prompt.png", "Tools")
    b.confirm_tool_change(2)
    b.set_work_offset("G55", {0: 6.0, 1: 3.0, 2: -2.5})
    settle(win, 0.2)
    win.tools.spin_number.setValue(2)
    shot(win, "tools.png", "Tools")
    win.offsets.table.selectRow(1)
    shot(win, "offsets.png", "Offsets")
    # Run from line: the confirmation the operator sees, then the armed state.
    win.edit.open_file(os.path.join(ROOT, "examples", "demo_tool_change_part.ngc"))
    win.edit.load_to_controller()
    settle(win, 0.2)
    from machine.resume import plan_resume
    s = b.snapshot
    plan = plan_resume(win.run._source_text, 12, {t.number: t for t in s.tools},
                       current_tool=s.tool, tlo_active=True)
    dlg = win.run.build_confirm_dialog(plan)
    dlg.show()
    settle(win, 0.15)
    dlg.grab().save(os.path.join(OUT, "run-resume-confirm.png"))
    print(os.path.join(OUT, "run-resume-confirm.png"))
    dlg.close()
    win.run.confirm = lambda plan: True
    win.run.spin_line.setValue(12)
    win.run.request_resume()
    shot(win, "run-resume-armed.png", "Run")
    win.help.search.setText("tool change")
    shot(win, "help.png", "Help")
    sp = win.sim_panel
    knob_i, rapid_i = sp.knob.currentIndex(), sp.rapid.currentIndex()
    sp.knob.setCurrentIndex(sp.knob.findText("Throw 5 (unassigned)"))
    sp.rapid.setCurrentIndex(sp.rapid.findText("Throw 6 (unassigned)"))
    settle(win, 0.5)
    shot(win, "manual-reserved-throws.png")
    sp.knob.setCurrentIndex(knob_i)
    sp.rapid.setCurrentIndex(rapid_i)
    settle(win, 0.5)
    win.sim_panel.chk["I14"].setChecked(True)
    b.panel_turn(0, 30)
    settle(win, 0.3)
    shot(win, "manual-vfd-fault.png")
    win.close()

    sim = MainWindow(create_backend("sim"), start_timer=False)
    sim.resize(1920, 1080)
    sim.show()
    settle(sim, 0.2)
    shot(sim, "sim-not-connected.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
