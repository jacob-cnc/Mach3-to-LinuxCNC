"""Fake HAL only. A configured device must never look clear after a failed read."""
import pytest

from gui.probing.probing_tab import ProbingTab
from gui.setup.diagnostics_tab import DiagnosticsTab
from gui.unit_state import UnitState
from machine.interface import OperatingMode
from machine.live_backend import LiveBackend
from machine.probing import ProbeConfig, ProbeSettings, probe_block_reason
from tests.backend.test_live_backend import FakeComp, fake_linuxcnc, write_ini


@pytest.mark.parametrize("sid,pin", [("I12", "probe-work"), ("I13", "probe-tool")])
@pytest.mark.parametrize("failure", ["exception", "none", "unlinked"])
def test_input_recovery(tmp_path, qtbot, sid, pin, failure):
    mod, _, _ = fake_linuxcnc(write_ini(tmp_path, "sim"))
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    backend._comp = FakeComp({"probe-work": False, "probe-tool": False})
    backend._bound = set(backend._comp)
    backend._probe_cfg = ProbeConfig(work_probe=True, tool_setter=True)
    tab = ProbingTab(backend, UnitState())
    diag = DiagnosticsTab()
    qtbot.addWidget(tab)
    qtbot.addWidget(diag)

    def show(label, reading):
        snap = backend.poll()
        tab.update_snapshot(snap)
        diag.update_snapshot(snap)
        assert tab.device_chips[sid].text() == label
        assert diag.table.item(diag._row[sid], 5).text() == reading
        return snap

    show("ready, no contact", "present")
    if failure == "exception":
        del backend._comp[pin]
    elif failure == "none":
        backend._comp[pin] = None
    else:
        backend._bound.remove(pin)
    snap = show("unavailable", "unavailable")
    for kind in ("z_down", "tool", "setter_cal", "bore", "boss", "corner"):
        reason = probe_block_reason(snap, backend.mode, backend.probe_config(),
                                    ProbeSettings(), kind=kind)
        assert sid in reason and "unavailable" in reason
    backend._bound.add(pin)
    backend._comp[pin] = True
    show("contact", "triggered")
    backend._comp[pin] = False
    show("ready, no contact", "present")
    backend._probe_cfg = ProbeConfig()
    show("not installed", "not installed")
