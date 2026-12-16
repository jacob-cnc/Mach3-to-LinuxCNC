"""Manual setup through operator controls with neither optional sensor fitted."""
import pytest

from functools import partial
from pathlib import Path
import re

from gui.main_window import MainWindow
from machine.factory import create_backend
from tests.gui.test_main_window import make_ready, step


@pytest.fixture
def win(qtbot, clock, monkeypatch):
    from machine import mock_backend
    monkeypatch.setattr(mock_backend, "MockBackend", partial(mock_backend.MockBackend, clock=clock))
    backend = create_backend("offline")
    window = MainWindow(backend, start_timer=False)
    qtbot.addWidget(window)
    return window


@pytest.mark.parametrize("metric", [False, True])
def test_manual_setup_without_sensors(win, clock, metric):
    b = win.backend
    make_ready(win, clock)
    cfg = b.probe_config()
    assert not cfg.work_probe and not cfg.tool_setter
    if metric:
        win.ribbon.btn_mm.click()
    step(win, clock, .1)
    start = b.snapshot
    ini = Path(__file__).resolve().parents[2] / "config/sim/industry-mill-sim.ini"
    homes = [float(x) for x in re.findall(r"^HOME\s*=\s*([-0-9.]+)", ini.read_text(), re.M)]
    assert homes == [15.5, 11.5, 0]
    assert [a.machine_in for a in start.axes] == homes
    tools = win.tools
    win.tabs.setCurrentWidget(tools)
    tools.spin_number.setValue(2)
    for field, inches in ((tools.entry_dia, .125), (tools.entry_z, .625)):
        field.edit.setText(str(inches * (25.4 if metric else 1)))
        field.edit.setModified(True)
    tools.btn_save.click()
    step(win, clock, .1)
    saved = next(t for t in b.snapshot.tools if t.number == 2)
    assert saved.z_offset_in == pytest.approx(.625)
    assert saved.diameter_in == pytest.approx(.125)

    def change(number):
        win.tabs.setCurrentWidget(tools)
        tools.spin_number.setValue(number)
        tools.btn_change.click()
        step(win, clock, .1)
        assert b.snapshot.tool_change_request == number
        assert not tools.btn_save.isEnabled()
        win.tool_change.btn_confirm.click()
        step(win, clock, .1)
        assert b.snapshot.tool == number
        assert b.snapshot.tool_change_request is None

    change(1)
    win.tabs.setCurrentWidget(win.offsets)
    win.offsets.table.selectRow(1)
    assert win.offsets.activate().ok
    step(win, clock, .1)
    assert b.snapshot.active_wcs == "G55"
    win.tabs.setCurrentWidget(win.manual)
    for button in win.manual.touch_buttons:
        assert button.isEnabled()
        button.click()
        step(win, clock, .1)
    datum = b.snapshot
    assert [a.work_in for a in datum.axes] == pytest.approx([0, 0, 0])
    assert datum.offsets.wcs[0] == start.offsets.wcs[0]
    win.tabs.setCurrentWidget(tools)
    tools.spin_number.setValue(2)
    tools.btn_change.click()
    step(win, clock, .1)
    assert b.snapshot.tool_change_request == 2
    win.tool_change.btn_cancel.click()
    step(win, clock, .1)
    assert b.snapshot.tool_change_request is None and b.snapshot.tool == 1
    assert b.snapshot.offsets == datum.offsets
    assert not win.tool_change.btn_confirm.isEnabled()
    change(2)
    win.tabs.setCurrentWidget(win.probing)
    step(win, clock, .1)
    assert not win.probing.btn_probe.isEnabled()
    assert not win.probing.btn_measure_tool.isEnabled()
    final = b.snapshot
    assert final.offsets.wcs == datum.offsets.wcs
    assert [a.work_in for a in final.axes] == pytest.approx([0, 0, .375])
    assert [a.machine_in for a in final.axes] == [a.machine_in for a in start.axes]
    assert sum(r.command == "touch_off" for _, r, _ in b.command_log) == 3
