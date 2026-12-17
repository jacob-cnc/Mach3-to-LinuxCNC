"""Exercise GUI status failures without changing the controller or HAL inputs."""
import time

from gui.main_window import MainWindow
from machine.interface import OperatingMode
from machine.live_backend import STALE_AFTER_S


def check_recovery(factory, monkeypatch, *, require_hal=False):
    for session in range(2):
        backend = factory()
        assert backend.mode is OperatingMode.SIM and not backend.connect_error
        window = MainWindow(backend, start_timer=False)
        try:
            ribbon, diag = window.ribbon, window.diagnostics

            def readings():
                return [(diag.table.item(i, 4).text(), diag.table.item(i, 5).text())
                        for i in range(diag.table.rowCount())]

            def fresh():
                assert not window._display_failed
                assert ribbon.chip_link.text() == "LINK OK"
                assert ribbon.dro_caption.text() == "WORK"
                if require_hal:
                    assert diag.hal.rowCount() == len(backend._gui_pins) == len(backend.snapshot.hal_pins)
                    assert all(pin.bound for pin in backend.snapshot.hal_pins)
                # Use the existing poll. Never synthesize zero for absent status.
                for i, name in enumerate("XYZ"):
                    joint = backend._stat.joint[i]
                    current, peak = joint["ferror_current"], joint["ferror_highmark"]
                    axis = backend.snapshot.axes[i]
                    assert (axis.following_error_in, axis.following_peak_in) == (current, peak)
                    assert f"{name} {current:+.6f} / {peak:.6f}" in diag.following.text()
                assert len(readings()) == 39
                assert any(value != "--" for _, value in readings())
                assert not backend.command_log

            fresh()
            if session:
                assert window._last_request_seen == backend.snapshot.pending_start_request
                return
            pose = [ribbon.dro[a].text() for a in "XYZ"]
            stat = backend._stat

            class Delayed:
                def poll(self):
                    stat.poll()
                    time.sleep(STALE_AFTER_S + 0.05)

            class Lost:
                def poll(self):
                    raise RuntimeError("injected SIM status loss")

            with monkeypatch.context() as patch:
                patch.setattr(backend, "_stat", Delayed())
                window.tick()
                assert ribbon.chip_link.text() == "STALE"
                assert not window._display_failed
                assert "last received" in ribbon.dro_caption.text()
                assert all(v in ("", "--") or v.startswith("stale: ")
                           for row in readings() for v in row)
                assert "unavailable" in diag.following.text()
                assert diag._transitions[-1]["following"] is None
                assert not window.tools.btn_save.isEnabled()
            window.tick()
            fresh()
            assert [ribbon.dro[a].text() for a in "XYZ"] == pose
            with monkeypatch.context() as patch:
                patch.setattr(backend, "_stat", Lost())
                window.tick()
            # A hard loss stays locked even after the underlying status source returns.
            for _ in range(2):
                assert not window._display_failed
                assert ribbon.chip_link.text() == "NO LINK"
                assert "last received" in ribbon.dro_caption.text()
                assert ribbon.chip_state.text() == "UNKNOWN"
                assert [ribbon.dro[a].text() for a in "XYZ"] == pose
                assert readings() == [("", "--")] * 39
                assert diag.hal.rowCount() == 0
                assert "unavailable" in diag.following.text()
                assert diag._transitions[-1]["following"] is None
                assert not window.tools.btn_save.isEnabled()
                assert not backend.command_log
                window.tick()
        finally:
            window.close()
