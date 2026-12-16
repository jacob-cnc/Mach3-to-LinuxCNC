from pathlib import Path

import pytest

from gui.offsets.offsets_tab import OffsetsTab
from gui.unit_state import UnitState
from machine.interface import CommandStatus, OperatingMode
from machine.live_backend import LiveBackend
from tests.backend.test_live_backend import fake_linuxcnc, write_ini


@pytest.mark.parametrize("data", [None, "", "5241 0\n5242 0\n",
                                  "5241 0\n5242 nan\n5243 0\n",
                                  "5241 0\n5242 0\n5243 inf\n"])
def test_missing_inactive_row(qtbot, tmp_path, data):
    ini = Path(write_ini(tmp_path, "sim"))
    ini.write_text(ini.read_text() + "[RS274NGC]\nPARAMETER_FILE=offset.var\n")
    path = tmp_path / "offset.var"
    if data is not None:
        path.write_text(data)
    mod, st, calls = fake_linuxcnc(str(ini))
    st.g5x_index = 1
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    units = UnitState()
    tab = OffsetsTab(backend, units)
    qtbot.addWidget(tab)
    tab.update_snapshot(backend.poll())
    assert tab.table.item(0, 1).text() == "+0.0000"
    assert [tab.table.item(1, c).text() for c in (1, 2, 3)] == ["--"] * 3
    assert tab.table.item(1, 5).text() == "unavailable"
    tab.entries[0].set_value_in(1.25)
    tab.table.selectRow(1)
    assert tab.selected_name == "G54" and tab.entries[0].value_in() == 1.25
    units.toggle()
    assert tab.table.item(1, 1).text() == "--"
    path.write_text("5241 0\n5242 0\n5243 0\n")
    backend._file_cache.clear()
    tab.update_snapshot(backend.poll())
    assert tab.table.item(1, 1).text() == "+0.000"
    tab.select(1)
    tab.entries[0].set_value_in(0.75)
    path.unlink()
    lost = backend.poll()
    for repaint in (False, True):
        if repaint:
            tab.update_snapshot(lost)
        for response in (tab.set_all(), tab.activate()):
            assert response.status is CommandStatus.REJECTED
            assert "unavailable" in response.reason.lower()
    assert not tab.btn_activate.isEnabled() and not tab.btn_set_all.isEnabled()
    assert tab.entries[0].value_in() == 0.75
    path.write_text("5241 1\n5242 0\n5243 0\n")
    backend._file_cache.clear()
    tab.update_snapshot(backend.poll())
    assert "changed" in tab.lbl_editing.text()
    assert tab.entries[0].value_in() == 0.75
    tab.btn_reload.click()
    assert tab.entries[0].value_in() == 1.0
    assert not calls
