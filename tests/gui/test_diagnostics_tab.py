"""P4.8 diagnostics matrix: no retained readings after link loss."""

import dataclasses

import pytest

from gui.setup.diagnostics_tab import DiagnosticsTab
from machine.interface import (
    CommandResult, CommandStatus, Diagnostic, Freshness, MachineSnapshot, OperatingMode,
)
from machine.mock_backend import MockBackend


@pytest.fixture
def tab(qtbot):
    t = DiagnosticsTab()
    qtbot.addWidget(t)
    return t


def cell(tab, sid, col=5):
    return tab.table.item(tab._row[sid], col).text()


def test_missing_row_clears_previous_reading(tab):
    # Codex P4.8 "Missing row": O00 shown, then a disconnected snapshot with an
    # empty diagnostics map must not leave the old command visible.
    on = MachineSnapshot(mode=OperatingMode.OFFLINE, connected=True,
                         freshness=Freshness.FRESH,
                         diagnostics={"O00": Diagnostic(True, True)})
    tab.update_snapshot(on)
    assert cell(tab, "O00") == "ON" and cell(tab, "O00", 4) == "ON"
    tab.update_snapshot(MachineSnapshot(mode=OperatingMode.OFFLINE))
    assert cell(tab, "O00") == "--" and cell(tab, "O00", 4) == ""
    assert "Not connected" in tab.link_note.text()
    # Connected again but the row is absent: still unknown, never the old value.
    tab.update_snapshot(dataclasses.replace(on, diagnostics={}))
    assert cell(tab, "O00") == "--"


def test_every_row_unknown_when_disconnected(tab, clock):
    b = MockBackend(clock=clock)
    tab.update_snapshot(b.poll())
    assert all(cell(tab, sid) == "not fitted" for sid in ("I00", "I02", "I04", "I06", "I07", "I08"))
    assert all(cell(tab, sid) == "home switch clear" for sid in ("I01", "I03", "I05"))
    assert any(cell(tab, sid) != "--" for sid in tab._row)
    b.disconnect()
    tab.update_snapshot(b.poll())
    assert all(cell(tab, sid) == "--" for sid in tab._row)
    assert all(tab.table.item(r, 4).text() == "" for r in range(tab.table.rowCount()))


def test_stale_readings_are_labelled(tab, clock):
    b = MockBackend(clock=clock)
    tab.update_snapshot(b.poll())
    b.inject_stale(True)
    s = b.poll()
    assert s.freshness is not Freshness.FRESH
    tab.update_snapshot(s)
    shown = [cell(tab, sid) for sid in tab._row if cell(tab, sid) != "--"]
    assert shown and all(v.startswith("stale: ") for v in shown)
    assert "may be out of date" in tab.link_note.text()


def test_reconnect_does_not_replay_command_log(tab, clock):
    b = MockBackend(clock=clock)
    tab.add_command(CommandResult("r7", "machine_on", CommandStatus.ACCEPTED), "")
    b.disconnect()
    tab.update_snapshot(b.poll())
    b.reconnect()
    tab.update_snapshot(b.poll())
    assert tab.log.rowCount() == 1
    assert "Connected" in tab.link_note.text()


def test_controller_messages_join_the_command_log_once(tab, clock):
    b = MockBackend(clock=clock)
    b.add_log_listener(tab.add_command)
    r = b.machine_on()                      # rejected: E-stop is active
    assert not r.ok
    b._msg("controller says no")
    tab.update_snapshot(b.poll())
    tab.update_snapshot(b.poll())           # drained: not repeated
    rows = [[tab.log.item(i, c).text() for c in range(5)] for i in range(tab.log.rowCount())]
    assert [row[1:4] for row in rows] == [[r.request_id, "machine_on", "rejected"],
                                          ["-", "controller", "message"]]
    assert rows[1][4] == "controller says no"


def test_scale_counts_and_board_trip(tab, tmp_path):
    from types import SimpleNamespace
    from machine.live_backend import LiveBackend, GUI_PINS, SCALE_PINS, SPINDLE_MONITORS
    from tests.backend.test_hal_connection_result import Component
    from tests.backend.test_live_backend import fake_linuxcnc, write_ini

    profile = write_ini(tmp_path, "live")
    with open(profile, "a") as stream:
        stream.write("[TRAJ]\nLINEAR_UNITS = inch\n")
    mod, st, calls = fake_linuxcnc(profile)
    c = Component()
    hal = SimpleNamespace(
        HAL_BIT=1, HAL_FLOAT=2, HAL_S32=3, HAL_IN=4, HAL_OUT=5,
        component=lambda name: c,
        get_info_signals=lambda: [{"NAME": n} for n, _, _ in GUI_PINS + SCALE_PINS + SPINDLE_MONITORS],
        connect=lambda pin, signal: False,
    )
    b = LiveBackend(OperatingMode.LIVE, linuxcnc_module=mod, hal_module=hal)
    st.joint = [dict(velocity=0, min_hard_limit=i == 0, max_hard_limit=i == 1,
                     override_limits=False) for i in range(3)]
    c.update({"mesa-link-trip": False, "x-scale-counts": 0,
              "y-scale-counts": -1234, "z-scale-counts": 5678})
    tab.update_snapshot(b.poll())

    def reading(pin):
        return next(tab.hal.item(r, 4).text() for r in range(tab.hal.rowCount())
                    if tab.hal.item(r, 0).text() == pin)

    for axis in "xyz":
        c.update({axis + "-pos-cmd": 0.125, axis + "-pos-fb": -0.25,
                  axis + "-pulse-estimate": 4.5})
    tab.update_snapshot(b.poll())
    for axis in "xyz":
        assert reading(axis + "-pos-cmd") == "+0.125000 in motor"
        assert reading(axis + "-pos-fb") == "-0.250000 in motor"
        assert reading(axis + "-pulse-estimate") == "+4.500000 in motor"
    c["x-pos-fb"] = float("nan")
    tab.update_snapshot(b.poll())
    assert reading("x-pos-fb") == "--"
    assert reading("x-pulse-estimate") == "+4.500000 in motor"
    st.joint[0].update(ferror_current=-0.0002, ferror_highmark=0.0005)
    st.joint[1].update(ferror_current=float("nan"), ferror_highmark=-1.0)
    snap = b.poll()
    tab.update_snapshot(snap)
    assert "X -0.000200 / 0.000500" in tab.following.text()
    assert "Y -- / --" in tab.following.text() and "Z -- / --" in tab.following.text()
    # SIM tester: LiveBackend must report joint velocity (Manual "Jog feed").
    assert snap.axes[0].velocity_in_s == 0
    st.joint[0]["velocity"] = 0.5
    st.joint[1]["velocity"] = float("nan")
    moving = b.poll()
    assert moving.axes[0].velocity_in_s == 0.5 and moving.axes[0].moving
    assert moving.axes[1].velocity_in_s == 0.0
    st.joint[0]["velocity"] = st.joint[1]["velocity"] = 0
    tab.update_snapshot(dataclasses.replace(snap, freshness=Freshness.STALE))
    assert "unavailable" in tab.following.text()
    assert reading("x-pulse-estimate") == "--"
    tab.update_snapshot(b.poll())
    assert cell(tab, "I01") == cell(tab, "I05") == "home switch clear"
    assert cell(tab, "I03") == "home switch tripped"
    assert cell(tab, "I00") == "not fitted"
    assert tab.scale_note.text().split() == ["Raw", "scale", "counts", "X", "0",
                                            "Y", "-1234", "Z", "5678"]
    assert tab.capture.isEnabled()
    tab.capture.click()
    tab.update_snapshot(b.poll())
    assert tab.capture.text() == "Record F09 end"
    c["x-scale-counts"] = -5080
    tab.capture.click()
    tab.update_snapshot(b.poll())
    import json
    pair = json.loads(tab.log.item(tab.log.rowCount()-1, 4).text())
    assert [v[1:] for v in pair] == [[0, -1234, 5678], [-5080, -1234, 5678]]
    tab.capture.click()
    tab.update_snapshot(b.poll())
    tab.update_snapshot(dataclasses.replace(b.poll(), freshness=Freshness.STALE))
    assert not tab.capture.isEnabled() and tab.capture.text() == "Record F09 start"
    assert tab.log.item(tab.log.rowCount()-1, 3).text() == "discarded"
    c.update({"spindle-on": True, "spindle-run-enable": False,
              "spindle-speed": 7500.5, "spindle-forward": False, "spindle-reverse": True})
    tab.update_snapshot(b.poll())
    assert cell(tab, "S01", 4) == "7500.5 rpm cmd"
    assert cell(tab, "S02", 4) == "REV request"
    assert cell(tab, "S01") == cell(tab, "S02") == "--"
    c.update({"spindle-speed": float("nan"), "spindle-forward": True})
    tab.update_snapshot(b.poll())
    assert cell(tab, "S01", 4) == ""
    assert cell(tab, "S02", 4) == "conflicting requests"
    c.update({"spindle-speed": 7500.5, "spindle-reverse": False})
    tab.update_snapshot(b.poll())
    assert cell(tab, "O00", 4) == "off (inhibited)"
    assert cell(tab, "O00") == "--"
    c["spindle-run-enable"] = True
    tab.update_snapshot(b.poll())
    assert cell(tab, "O00", 4) == "ON" and cell(tab, "O00") == "--"
    b._bound.remove("x-pos-cmd")
    b._bound.remove("y-scale-counts")
    tab.update_snapshot(b.poll())
    assert reading("x-pos-cmd") == "--"
    assert "Y --" in tab.scale_note.text()
    assert not tab.capture.isEnabled()
    c["mesa-link-trip"] = True
    tab.update_snapshot(b.poll())
    assert cell(tab, "I03") == "--"
    assert "fault latched" in tab.scale_note.text()
    assert "unavailable" in tab.following.text()
    assert cell(tab, "S01", 4) == cell(tab, "S02", 4) == ""
    assert cell(tab, "O00", 4) == "" and cell(tab, "O00") == "--"
    for row in range(tab.hal.rowCount()):
        if tab.hal.item(row, 0).text().endswith("-scale-counts"):
            assert tab.hal.item(row, 4).text() == "--"
    assert reading("y-pos-fb") == reading("z-pulse-estimate") == "--"
    b._bound.remove("mesa-link-trip")
    tab.update_snapshot(b.poll())
    assert tab.scale_note.text() == "Scale counts unavailable"
    assert not calls


def test_absent_panel_preserves_cabinet_inputs_and_fixed_overrides(tab, tmp_path, qtbot):
    from types import SimpleNamespace
    from gui.manual.manual_tab import ManualTab
    from gui.unit_state import UnitState
    from machine.live_backend import LiveBackend, GUI_PINS, SCALE_PINS
    from tests.backend.test_hal_connection_result import Component
    from tests.backend.test_live_backend import fake_linuxcnc

    ini = tmp_path / "no-panel.ini"
    ini.write_text("[MILL_GUI]\nPROFILE = live\nPANEL = absent\n")
    mod, st, calls = fake_linuxcnc(str(ini))
    c = Component()
    hal = SimpleNamespace(
        HAL_BIT=1, HAL_FLOAT=2, HAL_S32=3, HAL_IN=4, HAL_OUT=5,
        component=lambda name: c,
        get_info_signals=lambda: [{"NAME": n} for n, _, _ in GUI_PINS + SCALE_PINS],
        connect=lambda pin, signal: False,
    )
    b = LiveBackend(OperatingMode.LIVE, linuxcnc_module=mod, hal_module=hal)
    c.update({"jog-select": 0, "rapid-select": 2, "feed-override": 1.0,
              "spindle-override": 1.0, "cycle-start": False, "cycle-pause": True,
              "mesa-link-trip": False, "jog-enable": False})
    snap = b.poll()
    tab.update_snapshot(snap)
    assert not snap.panel.connected and snap.panel.pause_pressed
    assert not any(n.startswith("mpg-") for n in c)
    assert cell(tab, "I11") == "pressed"
    assert cell(tab, "P00") == cell(tab, "P06") == "not fitted"
    assert cell(tab, "P03") == "fixed 100%"
    assert snap.panel.rapid.requested == 0.25
    manual = ManualTab(b, UnitState(), None)
    qtbot.addWidget(manual)
    manual.update_snapshot(snap)
    assert "not fitted" in manual.lbl_per_count.text()
    assert not manual.btn_incr.isEnabled() and not manual.btn_vel.isEnabled()
    assert manual.lbl_jog_feed.text() == "--"
    assert not calls

    # With no wheels, a limit override cannot be recovered from this screen.
    st.task_state = mod.STATE_OFF
    st.joint = [dict(velocity=0, min_hard_limit=i == 0, max_hard_limit=False,
                     override_limits=False) for i in range(3)]
    c.update({"estop-ok": True, "vfd-fault": False})
    b._cmd.override_limits = lambda: calls.append("override")
    manual.update_snapshot(b.poll())
    assert not manual.btn_override.isEnabled()
    assert "X limit" in manual.lbl_limits.text()
    assert "no handwheels" in manual.btn_home.toolTip()
    assert not b.override_limits().ok
    assert not b.machine_on().ok
    st.joint[0].update(min_hard_limit=False, override_limits=True)
    manual.update_snapshot(b.poll())
    assert "override active" in manual.lbl_limits.text()
    assert not b.machine_on().ok
    assert not calls
    st.joint[0]["override_limits"] = False
    b.poll()
    assert b.machine_on().ok


@pytest.mark.parametrize("axis", range(3))
def test_mock_limit_status_tracks_injected_switch(tab, clock, axis):
    backend = MockBackend(clock=clock)
    for made in (True, False):
        backend.inject_limit(axis, made)
        snapshot = backend.poll()
        tab.update_snapshot(snapshot)
        for i, sid in enumerate(("I01", "I03", "I05")):
            tripped = made and i == axis
            assert snapshot.axes[i].on_limit == tripped
            assert cell(tab, sid) == ("home switch tripped" if tripped else "home switch clear")


def test_f09_signed_changes_and_interrupted_capture(tab):
    from machine.interface import HalPin

    def poll(seq, x, y=20, z=-30, freshness=Freshness.FRESH):
        pins = tuple(HalPin(a + "-scale-counts", "s32", "in", True, value)
                     for a, value in zip("xyz", (x, y, z)))
        tab.update_snapshot(MachineSnapshot(
            mode=OperatingMode.LIVE, sequence=seq, timestamp=seq / 10,
            connected=True, freshness=freshness,
            hal_pins=pins + (HalPin("mesa-link-trip", "bit", "in", True, False),)))

    poll(1, 10)
    tab.capture.click()
    poll(2, 10)
    poll(3, 8, 23)
    assert "Since start (counts): X -2  Y +3  Z +0" in tab.scale_note.text()
    poll(4, 8, freshness=Freshness.STALE)
    assert "Since start" not in tab.scale_note.text()
    assert tab.capture.text() == "Record F09 start"
    poll(5, 2**31 - 1)
    tab.capture.click()
    poll(6, 2**31 - 1)
    poll(7, -2**31)
    assert tab.capture.text() == "Record F09 start"
    assert "wrap" in tab.log.item(tab.log.rowCount() - 1, 4).text()
    assert "Since start" not in tab.scale_note.text()


def test_optional_scale_replay(qtbot, tmp_path, monkeypatch):
    from gui.setup import diagnostics_tab as mod

    path = tmp_path / "scale recording.html"
    monkeypatch.setattr(mod, "REPLAY", path)
    missing = DiagnosticsTab()
    qtbot.addWidget(missing)
    assert not hasattr(missing, "replay")
    path.write_text("fixture")
    calls = []
    monkeypatch.setattr(mod.QDesktopServices, "openUrl", lambda url: calls.append(url) or True)
    view = DiagnosticsTab()
    qtbot.addWidget(view)
    view.replay.click()
    assert len(calls) == 1 and calls[0].isLocalFile()
    assert mod.Path(calls[0].toLocalFile()) == path
    path.unlink()
    view.replay.click()
    assert len(calls) == 1 and "unavailable" in view.replay.text()
