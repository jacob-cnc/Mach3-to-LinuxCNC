"""GUI-in-SIM check of the Tools and Offsets draft conflict chips.

Saves T3 and sets G54 through the GUI, requires no false conflict after our own
readback (LinuxCNC reads 0.5 back as 0.49999999999999994), then changes each row
with an external G10 and requires the conflict to stick until Reload.
Start SIM headless first (MILL_HEADLESS=1), then:

  QT_QPA_PLATFORM=offscreen python tools/sim_draft_conflicts.py OUT_DIR
"""
import os, subprocess, sys, time
sys.path.insert(0, os.getcwd())
from PyQt5.QtWidgets import QApplication
from gui.main_window import MainWindow, apply_theme, enable_lathe_dpi
from machine.factory import create_backend
from machine.interface import mdi_block_reason, link_block_reason
enable_lathe_dpi(); app = QApplication([]); apply_theme(app)
b = create_backend("sim"); win = MainWindow(b); win.resize(1920, 1080); win.show()
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
def wait(sec, until=None):
    end = time.monotonic() + sec
    while time.monotonic() < end:
        app.processEvents(); time.sleep(0.02)
        if until and until(b.snapshot): return True
    return until(b.snapshot) if until else True
def tab(name):
    for i in range(win.tabs.count()):
        if win.tabs.tabText(i) == name: win.tabs.setCurrentIndex(i)
    wait(0.3)
def shot(n): wait(0.2); win.grab().save(f"{OUT}/{n}.png")
def mdi(t, observed):
    # A screenshot may outlast the freshness window on a slow SIM host.
    before = b.snapshot.sequence
    assert wait(15, lambda s: s.sequence != before and not mdi_block_reason(s)), (
        mdi_block_reason(b.snapshot) or "No new SIM snapshot after capture")
    before = b.snapshot.sequence
    r = b.mdi(t); assert r.ok, r.reason
    # An idle snapshot can predate the queued G10. Require its actual edit.
    assert wait(10, lambda s: s.sequence != before and not link_block_reason(s)
                and s.at_rest and observed(s)), f"No settled readback for {t}"
wait(2); win.ribbon.btn_reset.click(); wait(1); win.ribbon.btn_power.click()
assert wait(3, lambda s: s.power.value == "on")
win.manual.btn_home.click(); assert wait(60, lambda s: s.all_homed and s.at_rest)
T = win.tools
tab("Tools")
T.spin_number.setValue(3); wait(0.5)
T.entry_dia.set_value_in(0.125); T.entry_z.set_value_in(1.75); T.edit_comment.setText("draft test")
assert T.btn_save.isEnabled(), T.btn_save.toolTip()
T.btn_save.click(); print("TOOL saved chip immediately:", repr(T.chip_edit.text()))
assert wait(5, lambda s: any(t.number == 3 and abs(t.z_offset_in - 1.75) < 1e-9 for t in s.tools))
wait(1.5)
print("TOOL after readback:", repr(T.chip_edit.text()), "reload visible:", not T.btn_reload.isHidden())
assert "changed" not in T.chip_edit.text() and "Waiting" not in T.chip_edit.text(), T.chip_edit.text()
assert T.btn_reload.isHidden()
shot("tool-after-save")
mdi("G10 L1 P3 Z2.0", lambda s: any(t.number == 3 and abs(t.z_offset_in - 2.0) < 1e-9 for t in s.tools))
wait(3)
print("TOOL after external G10:", repr(T.chip_edit.text()), "reload visible:", not T.btn_reload.isHidden(), "save enabled:", T.btn_save.isEnabled())
assert "changed" in T.chip_edit.text() and not T.btn_reload.isHidden() and not T.btn_save.isEnabled()
shot("tool-external-conflict")
wait(3); assert "changed" in T.chip_edit.text(), "tool conflict did not stick"
T.btn_reload.click(); wait(1.5)
print("TOOL after Reload:", repr(T.chip_edit.text()), "z entry:", T.entry_z.value_in())
assert "changed" not in T.chip_edit.text() and abs(T.entry_z.value_in() - 2.0) < 1e-9
O = win.offsets
tab("Offsets"); O.select(0); wait(0.5)
for a, v in enumerate((0.5, 0.25, -0.1)): O.entries[a].set_value_in(v)
assert O.btn_set_all.isEnabled(), O.btn_set_all.toolTip()
O.btn_set_all.click(); print("OFFS immediately:", repr(O.lbl_editing.text()))
assert wait(5, lambda s: abs(s.offsets.wcs[0][0] - 0.5) < 1e-9); wait(1.5)
print("OFFS after readback:", repr(O.lbl_editing.text()), "reload visible:", not O.btn_reload.isHidden())
assert O.btn_reload.isHidden() and "changed" not in O.lbl_editing.text().lower() and "Waiting" not in O.lbl_editing.text()
shot("offset-after-set")
mdi("G10 L2 P1 X1.5", lambda s: abs(s.offsets.wcs[0][0] - 1.5) < 1e-9); wait(3)
print("OFFS after external G10:", repr(O.lbl_editing.text()), "reload visible:", not O.btn_reload.isHidden(), "set enabled:", O.btn_set_all.isEnabled())
assert not O.btn_reload.isHidden() and not O.btn_set_all.isEnabled()
shot("offset-external-conflict")
wait(3); assert not O.btn_reload.isHidden(), "offset conflict did not stick"
O.btn_reload.click(); wait(1.5)
print("OFFS after Reload:", repr(O.lbl_editing.text()), "x entry:", O.entries[0].value_in())
assert O.btn_reload.isHidden() and abs(O.entries[0].value_in() - 1.5) < 1e-9
print("DRAFTS OK"); b.close()
