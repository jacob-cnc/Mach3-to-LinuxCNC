"""Offline trace tests. No controller bindings required."""
import json
from types import SimpleNamespace

import pytest

from tests.sim_ack import save_trace, traced_class


class Fake:
    def _connect(self):
        self._cmd = SimpleNamespace(serial=1, mode=self.mode, mdi=self.mdi,
                                    wait_complete=self.wait)
        self._stat = SimpleNamespace(echo_serial_number=0)
        self.calls = []

    def mode(self, m):
        self.calls.append(m)
        self._cmd.target.serial += 1

    def mdi(self, text):
        self.calls.append(text)

    def wait(self, timeout):
        self.calls.append(timeout)
        if timeout == 1:
            self._cmd.mode(9)  # deliberately inject an overlapping write
            return -1
        raise ValueError("private")

    def poll(self):
        self._stat.echo_serial_number = 2
        return SimpleNamespace(connected=True, freshness=SimpleNamespace(value="fresh"))


def test_trace(tmp_path):
    events = []
    first = tmp_path / "first.jsonl"
    backend = traced_class(Fake, events, first)()
    backend._connect()
    backend._cmd.mdi("private")
    assert backend._cmd.wait_complete(1) == -1
    assert backend.calls == ["private", 1, 9]
    assert backend._cmd.serial == 2
    assert not first.exists()
    backend.poll()
    assert json.loads(first.read_text().splitlines()[-1])["event"] == "poll_after_timeout"
    backend.poll()
    with pytest.raises(ValueError, match="private"):
        backend._cmd.wait_complete(2)
    backend._connect()
    backend._cmd.mode(3)
    path = tmp_path / "trace.jsonl"
    save_trace(path, events)
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert rows == events
    assert "private" not in path.read_text()
    assert [r["mode"] for r in rows if r["event"] == "begin" and r["waiting"]] == [9]
    assert [r["serial"] for r in rows if r.get("result") == -1] == [2]
    assert [r["cached"]["echo_serial_number"] for r in rows
            if r["event"] == "poll_after_timeout"] == [2]
    assert rows[-1]["connection"] == 2
    assert rows[-1]["waiting"] == 0
    with pytest.raises(FileExistsError):
        save_trace(path, events)


def test_adopted_backend_idle_return_then_timeout(tmp_path):
    from machine.interface import CommandStatus, Freshness, OperatingMode
    from machine.live_backend import ACK_TIMEOUT_S, LiveBackend
    from tests.backend.test_live_backend import fake_linuxcnc, write_ini

    events = []
    now = [100.]
    mod, stat, calls = fake_linuxcnc(write_ini(tmp_path, "sim"))
    stat.task_state = mod.STATE_ON
    stat.task_mode = mod.MODE_AUTO
    b = traced_class(LiveBackend, events)(OperatingMode.SIM, linuxcnc_module=mod,
                                          clock=lambda: now[0])
    pins = {"estop-ok": True, "estop-ok-valid": True,
            "vfd-fault": False, "vfd-fault-valid": True}
    b._comp = pins
    b._bound = set(pins)

    def timeout(seconds):
        assert seconds == ACK_TIMEOUT_S
        now[0] += seconds
        return -1

    b._cmd.target.wait_complete = timeout
    b.poll()
    assert b.mdi("G20").status is CommandStatus.TIMED_OUT
    assert b.snapshot.freshness is Freshness.STALE
    assert b.mdi("G20").status is CommandStatus.REJECTED
    assert calls == [("mode", mod.MODE_MANUAL), ("mode", mod.MODE_MDI)]
    assert [(r["caller"], r["waiting"]) for r in events if r["event"] == "begin"] == [
        ("_return_to_manual_if_idle", 0), ("_mode", 0), ("_wait", 0)]
    stat.task_mode = mod.MODE_MANUAL
    assert b.poll().freshness is Freshness.FRESH
    assert events[-1]["event"] == "poll_after_timeout"
