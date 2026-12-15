"""P4.4 full window checks using only the offline mock."""
import pytest

from tests.gui.test_main_window import make_ready, step, win  # noqa: F401


@pytest.mark.parametrize("program_units", ["G20", "G21"])
def test_display_round_trips_preserve_mdi_and_machine(win, clock, program_units):
    make_ready(win, clock)
    backend = win.backend
    assert backend.mdi(program_units).ok
    step(win, clock, 0.1)
    literal = "G21 G1 X25.400 F254" if program_units == "G20" else "G20 G1 X1.000 F10"
    win.manual.mdi_line.setText(literal)
    before = backend.snapshot
    count = len(backend.command_log)
    for _ in range(5):
        for button in (win.ribbon.btn_mm, win.ribbon.btn_in):
            button.click()
            step(win, clock, 0.04)
            assert win.units.is_metric == (button is win.ribbon.btn_mm)
            now = backend.snapshot
            assert now.program_units == program_units
            assert now.tools == before.tools
            assert now.offsets == before.offsets
            assert [a.machine_in for a in now.axes] == [a.machine_in for a in before.axes]
            assert win.manual.mdi_line.text() == literal
            assert len(backend.command_log) == count


def test_pending_tool_fields_survive_unit_switch_until_explicit_save(win, clock):
    step(win, clock, 0.1)
    tab = win.tools
    tab.spin_number.setValue(4)
    count = len(win.backend.command_log)
    for entry, value in ((tab.entry_dia, "0.123456"), (tab.entry_z, "-1.234567")):
        entry.edit.setText(value)
        entry.edit.setModified(True)
    for _ in range(5):
        for button in (win.ribbon.btn_mm, win.ribbon.btn_in):
            button.click()
            step(win, clock, 0.04)
            assert win.units.is_metric == (button is win.ribbon.btn_mm)
            assert tab.entry_dia.value_in() == pytest.approx(0.123456, abs=1e-10)
            assert tab.entry_z.value_in() == pytest.approx(-1.234567, abs=1e-10)
            assert all(t.number != 4 for t in win.backend.snapshot.tools)
            assert len(win.backend.command_log) == count
    assert tab.save_tool().ok
    step(win, clock, 0.04)
    tool = next(t for t in win.backend.snapshot.tools if t.number == 4)
    assert tool.diameter_in == pytest.approx(0.123456, abs=1e-10)
    assert tool.z_offset_in == pytest.approx(-1.234567, abs=1e-10)


@pytest.mark.parametrize("text", ["nan", "inf", "-Infinity", "1e999", "1e308"])
def test_invalid_length_reverts_without_commit(qtbot, text):
    from gui.components.widgets import LengthEntry
    from gui.unit_state import UnitState
    from machine.units import DisplayUnits

    units = UnitState()
    entry = LengthEntry(units, 0.5)
    qtbot.addWidget(entry)
    commits = []
    entry.committed.connect(commits.append)
    entry.edit.setText(text)
    entry.edit.setModified(True)
    units.set_units(DisplayUnits.MM)
    assert not commits
    assert entry.value_in() == 0.5
    assert entry.edit.text() == "12.700"
