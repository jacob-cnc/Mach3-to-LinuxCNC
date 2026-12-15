"""Offline display checks only. No controller or HAL component."""
from dataclasses import replace

import pytest

from machine.interface import Freshness, ProbeInput
from tests.gui.test_main_window import make_ready, win  # noqa: F401


@pytest.mark.parametrize("sid", ["I12", "I13"])
def test_unknown_contact_on_manual_tab(win, clock, sid):
    make_ready(win, clock)
    s = win.backend.snapshot
    for active, expected in ((False, "ready, no contact"), (None, "unavailable"),
                             (True, "contact"), (False, "ready, no contact")):
        device = ProbeInput(present=True, active=active)
        win.manual.update_snapshot(replace(s, probes={sid: device}))
        assert win.manual.probe_rows[sid].text() == expected


@pytest.mark.parametrize("connected", [True, False])
@pytest.mark.parametrize("made", [True, False])
def test_contact_labels_need_a_current_snapshot(win, clock, connected, made):
    make_ready(win, clock)
    m, p = win.manual, win.probing
    s = win.backend.snapshot
    current = replace(s, axes=tuple(replace(a, on_limit=made) for a in s.axes),
                      probes={k: ProbeInput(present=True, active=made) for k in ("I12", "I13")})
    lost = replace(current, connected=connected, freshness=Freshness.STALE)
    for snap in (current, lost, current):
        m.update_snapshot(snap)
        p.update_snapshot(snap)
        for device in ("I12", "I13"):
            expected = ("contact" if made else "ready, no contact") if snap is current else "unavailable"
            assert m.probe_rows[device].text() == p.device_chips[device].text() == expected
        if snap is lost:
            assert not m.btn_override.isEnabled() and not m.btn_home.isEnabled()
            assert "unavailable" in m.lbl_limits.text()
            assert "Override Limits" not in m.lbl_limits.text()
            assert [c.text() for c in m.homed_chips] == ["X ?", "Y ?", "Z ?"]
        else:
            assert [c.text() for c in m.homed_chips] == [x + (" LIMIT" if made else "") for x in "XYZ"]
