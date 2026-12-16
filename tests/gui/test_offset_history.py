"""A draft must never silently overwrite a changed work offset."""
from dataclasses import replace

import pytest

from gui.offsets.offsets_tab import OffsetsTab
from gui.unit_state import UnitState
from machine.interface import Freshness
from tests.conftest import ready


@pytest.fixture
def tab(qtbot, mock, clock):
    widget = OffsetsTab(mock, UnitState())
    qtbot.addWidget(widget)
    widget.update_snapshot(ready(mock, clock))
    widget.entries[0].set_value_in(1.25)
    return widget


@pytest.mark.parametrize("repaint", [False, True])
@pytest.mark.parametrize("action", ["all", "axis"])
def test_external_change(tab, mock, repaint, action):
    assert mock.set_work_offset("G54", {1: -2.0}).ok
    snap = mock.poll()
    if repaint:
        tab.update_snapshot(snap)
        tab.units.toggle()
    before = len(mock.command_log)
    result = tab.set_all() if action == "all" else tab.set_axis(0)
    assert mock.poll().offsets.wcs[0] == (0, -2, 0)
    assert not result.ok and "reload" in result.reason.lower()
    assert len(mock.command_log) == before + 1
    tab.update_snapshot(mock.snapshot)
    assert not tab.btn_set_all.isEnabled()
    assert tab.entries[0].value_in() == 1.25
    tab.btn_reload.click()
    assert tab.entries[1].value_in() == -2
    assert tab.btn_set_all.isEnabled()


def test_readback_and_unrelated_change(tab, mock):
    assert mock.set_work_offset("G55", {2: 3.0}).ok
    tab.update_snapshot(mock.poll())
    assert tab.set_axis(0).ok
    tab.update_snapshot(mock.poll())
    assert tab.btn_set_all.isEnabled()
    assert tab.set_all().ok
    assert mock.poll().offsets.wcs[1][2] == 3.0


@pytest.mark.parametrize("lost", [False, True])
def test_unavailable_offset_display(tab, mock, lost):
    snap = mock.snapshot
    bad = replace(snap, connected=False) if lost else replace(snap, freshness=Freshness.STALE)
    tab.update_snapshot(bad)
    tab.units.toggle()
    assert tab.lbl_active.text() == tab.lbl_tlo.text() == tab.lbl_g92.text() == "--"
    assert "unavailable" in tab.chip_g92.text()
    assert not tab.table.isEnabled() and not tab.btn_set_all.isEnabled()
    assert tab.table.item(0, 1).text() == "--"
    tab.update_snapshot(snap)
    assert tab.table.isEnabled() and tab.lbl_active.text() == "G54"
    assert tab.entries[0].value_in() == 1.25

    tab.update_snapshot(bad)
    assert not tab.set_all().ok
    assert mock.poll().offsets.wcs[0] == (0, 0, 0)


def test_readout_refresh_without_poll(tab, mock):
    table = replace(mock.snapshot.offsets, tool_length_in=1.0, g92=(0.0, -0.5, 0.0))
    tab.update_snapshot(replace(mock.snapshot, offsets=table))
    tab.units.toggle()
    assert tab.lbl_tlo.text() == tab.units.length(1.0)
    assert tab.units.length(-0.5) in tab.lbl_g92.text()


def test_changed_during_disconnect(tab, mock):
    tab.update_snapshot(replace(mock.snapshot, connected=False))
    assert mock.set_work_offset("G54", {2: -1.5}).ok
    tab.update_snapshot(mock.poll())
    assert not tab.btn_set_all.isEnabled()
    assert not tab.set_all().ok
    assert mock.poll().offsets.wcs[0] == (0, 0, -1.5)


@pytest.mark.parametrize("code,scale", [("G20", 1), ("G21", 25.4)])
def test_formatted_readback_only_once(tab, mock, code, scale):
    value = 0.123456789
    tab.entries[0].set_value_in(value)
    mock._snap = replace(mock.snapshot, program_units=code)
    tab.update_snapshot(mock.snapshot)
    assert tab.set_axis(0).ok
    result = mock.poll()
    rounded = float(f"{value * scale:.6f}") / scale
    row = (rounded, 0, 0)
    table = replace(result.offsets, wcs=(row, *result.offsets.wcs[1:]))
    tab.update_snapshot(replace(result, offsets=table))
    assert tab.btn_set_all.isEnabled()
    tab.update_snapshot(result)
    assert not tab.btn_set_all.isEnabled()


def test_activate_changed_row_needs_reload(tab, mock):
    tab.select(1)
    assert mock.set_work_offset("G55", {2: -1.5}).ok
    mock.poll()
    assert not tab.activate().ok
    assert mock.poll().active_wcs == "G54"
    tab.update_snapshot(mock.snapshot)
    assert not tab.btn_activate.isEnabled()
    tab.btn_reload.click()
    assert tab.activate().ok
    assert mock.poll().active_wcs == "G55"


def test_clear_unseen_shift_needs_refresh(tab, mock):
    mock._g92[1] = -0.375
    mock.poll()
    assert not tab.clear_g92().ok
    assert mock.poll().offsets.g92[1] == -0.375
    tab.update_snapshot(mock.snapshot)
    assert tab.clear_g92().ok
    assert mock.poll().offsets.g92 == (0, 0, 0)


def test_offset_conflict_survives_value_return(tab, mock):
    for value in (-2., 0.):
        assert mock.set_work_offset("G54", {1: value}).ok
        tab.update_snapshot(mock.poll())
    tab.units.toggle()
    assert not tab.btn_set_all.isEnabled()
    assert not tab.set_all().ok
    assert mock.poll().offsets.wcs[0] == (0, 0, 0)
    assert tab.entries[0].value_in() == 1.25
    tab.btn_reload.click()
    assert tab.entries[0].value_in() == 0
    assert tab.btn_set_all.isEnabled()


def test_repeat_click_while_waiting_for_own_offset(tab, mock):
    assert tab.set_axis(0).ok
    assert not tab.set_axis(0).ok
    tab.update_snapshot(mock.poll())
    assert tab.btn_set_all.isEnabled()


def test_delayed_offset_readback(tab, mock):
    before = mock.snapshot
    assert tab.set_axis(0).ok
    after = mock.poll()
    for _ in range(2):
        tab.update_snapshot(before)
        assert not tab.btn_set_all.isEnabled()
    tab.update_snapshot(after)
    assert tab.btn_set_all.isEnabled()
    assert tab.entries[0].value_in() == 1.25


def test_unexpected_offset_during_readback_needs_reload(tab, mock):
    assert tab.set_axis(0).ok
    saved = mock.poll()
    assert mock.set_work_offset("G54", {1: 2.}).ok
    tab.update_snapshot(mock.poll())
    tab.update_snapshot(saved)
    assert not tab.btn_set_all.isEnabled()
    assert not tab.set_all().ok


def test_float_noise_in_own_readback_is_not_a_conflict(tab, mock):
    """LinuxCNC SIM read 0.5 back as 0.49999999999999994 (SIM tester, 2026-12-16)."""
    for a, v in enumerate((0.5, 0.25, -0.1)):
        tab.entries[a].set_value_in(v)
    assert tab.set_all().ok
    snap = mock.poll()
    noisy = (0.49999999999999994, 0.24999999999999997, -0.1)
    wcs = (noisy,) + tuple(snap.offsets.wcs[1:])
    noisy_snap = replace(snap, offsets=replace(snap.offsets, wcs=wcs))
    tab.update_snapshot(noisy_snap)
    assert tab.btn_set_all.isEnabled()
    assert tab._conflict(noisy_snap) == ""
