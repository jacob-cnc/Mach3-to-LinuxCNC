"""PR4 isolated SIM abort during a work-probe search."""
from pathlib import Path

import pytest

from machine.probing import ProbeSettings
from tests.sim.test_sim_integration import (
    OperatingMode, _load_work_probe, _probe_settle, backend, ensure_on_and_homed,
    gets, halcmd, mdi_wait, ok, poll_for, sim,
)


def test_work_probe_abort(sim, backend):
    assert backend.mode is OperatingMode.SIM
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    for pin in ("sim-work-surface.in1", "sim-tool-setter.in1"):
        halcmd("setp", pin, "-100")
    _load_work_probe(backend)
    mdi_wait(backend, "G53 G0 Z-0.5")
    before = poll_for(backend, 10, lambda s: s.at_rest)
    assert before.axes[2].machine_in == pytest.approx(-0.5)
    assert before.spindle_dir == before.spindle_rpm_cmd == 0
    table = Path(sim).with_name("tool.tbl")
    original = table.read_bytes()
    request = backend.probe_cycle("work", ProbeSettings(fast_in_min=4))
    ok(request)
    try:
        moving = poll_for(backend, 10, lambda s: s.probe_busy and s.axes[2].machine_in < -0.55)
        assert moving.probe_busy and gets("probe-select") == "1"
        assert moving.spindle_dir == moving.spindle_rpm_cmd == 0
    finally:
        ok(backend.abort())
    stopped = _probe_settle(backend)
    assert stopped.at_rest and not stopped.probe_busy and gets("probe-select") == "0"
    assert -1.5 < stopped.axes[2].machine_in < -0.55
    for s in (stopped, poll_for(backend, 0.5)):
        result = s.probe_result
        assert result.request_id == request.request_id and not result.ok
        assert not result.machine_in and "aborted" in result.error.lower()
        assert s.axes[2].machine_in == pytest.approx(stopped.axes[2].machine_in)
        assert s.offsets == before.offsets and s.tools == before.tools
        assert table.read_bytes() == original
    print("SIM abort Z", stopped.axes[2].machine_in, "no result or offset change")
