"""The status ribbon sets the window's minimum width (mill PC, 2026-12-18:
Debian Qt 5.15.15 + Inter 4.1 made it 1945 px, 25 px wider than the 1920 panel,
so the right-hand end ran off the screen). Guard the worst-case readouts with
headroom for font differences between this box and the machine PC."""
from gui.main_window import LIVE_SCREEN_SIZE, MainWindow
from machine.mock_backend import MockBackend

HEADROOM = 120          # PC measured 67 px wider than the dev box for the same ribbon


def test_worst_case_ribbon_fits_the_panel_with_headroom(qtbot, clock):
    w = MainWindow(MockBackend(clock=clock), start_timer=False)
    qtbot.addWidget(w)
    r = w.ribbon
    for v in r.dro.values():
        v.setText("-0000.000")                       # mm, largest travel, sign
    r.chip_power.set("UNKNOWN", "warn")
    r.chip_state.set("NOT READY", "idle")
    r.lbl_spindle.setText("24000 rpm REV")
    r.lbl_feed.setText("F  25400.0 mm/min")
    r.lbl_tool.setText("T  99")
    r.chip_wcs.setText("G59.3")
    r.lbl_wcs_values.setText("X -0000.000\nY -0000.000\nZ -0000.000")
    r.chip_gunits.set("G21", "idle")
    r.chip_link.set("NO LINK", "error")
    r.lbl_seq.setText("seq 9999999")
    width, height = LIVE_SCREEN_SIZE
    w.resize(width, height)
    w.show()
    qtbot.waitExposed(w)
    assert r.minimumSizeHint().width() <= width - HEADROOM
    assert w.minimumSizeHint().width() <= width - HEADROOM
    assert w.minimumSizeHint().height() <= height
    assert (w.width(), w.height()) == (width, height)
