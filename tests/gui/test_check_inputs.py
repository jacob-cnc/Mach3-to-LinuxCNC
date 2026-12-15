"""P4.7 identity must track the data the checker receives, not display rounding."""
from dataclasses import replace

import pytest

from machine.interface import Freshness, ToolEntry
from tests.gui.test_snapshot_bytes import gate, staged  # noqa: F401


def changed(s, event):
    if event == "stale":
        return replace(s, freshness=Freshness.STALE)
    if event == "moving":
        return replace(s, axes=(replace(s.axes[0], moving=True), *s.axes[1:]))
    if event == "units":
        return replace(s, program_units="G21" if s.program_units == "G20" else "G20")
    if event == "pose":
        axis = replace(s.axes[0], machine_in=s.axes[0].machine_in + 0.00001)
        return replace(s, axes=(axis, *s.axes[1:]))
    if event == "tool":
        tool = replace(s.tools[0], z_offset_in=s.tools[0].z_offset_in + 0.0000001)
        return replace(s, tools=(tool, *s.tools[1:]))
    if event == "tlo":
        return replace(s, offsets=replace(s.offsets, tool_length_in=0.0000001))
    if event == "g92":
        return replace(s, offsets=replace(s.offsets, g92=(0., 0., 0.0000001)))
    if event == "wcs":
        return replace(s, offsets=replace(s.offsets, wcs=((0., 0.0000001, 0.), *s.offsets.wcs[1:])))
    raise AssertionError(event)


@pytest.mark.parametrize("event", ["stale", "moving", "units", "pose", "tool", "tlo", "g92", "wcs"])
@pytest.mark.parametrize("when", ["pending", "approved"])
def test_changed_check_input_never_revives(gate, mock, event, when):
    s = replace(mock.snapshot, tools=(ToolEntry(1, 1., .25),))
    assert not gate.begin_check(s)
    gate._pending[2].result(5)
    if when == "approved":
        gate.poll(s)
        assert gate.passed and not gate.start_block_reason(s)
    gate.poll(changed(s, event))
    gate.poll(s)
    assert not gate.checking and gate.passed is None
    assert gate.start_block_reason(s)


def test_cannot_begin_from_stale_status(gate, mock):
    assert "stale" in gate.begin_check(changed(mock.snapshot, "stale"))
    assert not gate.checker.calls
