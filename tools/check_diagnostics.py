"""P4.8 offline only. Pass a trusted GUI source tree, never a running profile."""
import os
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class Diagnostics(unittest.TestCase):
    def setUp(self):
        self.tab = DiagnosticsTab()
        self.addCleanup(self.tab.close)

    def test_sim_capture_round_trip(self):
        from tests.sim_capture import capture_pair
        from test_hal_capture import reports
        from check_hal_capture import audit_pair

        pins, signals = reports()
        calls = []

        def fake_halcmd(*args):
            calls.append(args)
            return {"sig": signals, "pin": pins}[args[-1]]

        with tempfile.TemporaryDirectory() as parent:
            folder = Path(parent) / "test29"
            self.assertEqual(capture_pair(fake_halcmd, str(folder)), (signals, pins))
            self.assertEqual(calls, [("-s", "show", "sig"), ("-s", "show", "pin")])
            self.assertEqual(audit_pair(folder), 25)
            with self.assertRaises(FileExistsError):
                capture_pair(fake_halcmd, str(folder))
            self.assertEqual(audit_pair(folder), 25)

    def test_register(self):
        expected = {}
        for line in (ROOT / "docs/hardware/io-register.md").read_text(encoding="utf8").splitlines():
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) == 7 and cells[3] in ("IN", "OUT"):
                self.assertNotIn(cells[0], expected)
                expected[cells[0]] = (cells[2], cells[3], cells[5])
        table = self.tab.table
        actual = {table.item(r, 0).text(): tuple(table.item(r, c).text() for c in (1, 2, 3))
                  for r in range(table.rowCount())}
        self.assertEqual(len(expected), 39)
        self.assertEqual(len(actual), table.rowCount())
        self.assertDictEqual(actual, expected)
        for widget in (table, self.tab.hal, self.tab.log):
            self.assertEqual(widget.editTriggers(), QTableWidget.NoEditTriggers)

    def test_window_event_history(self):
        backend = MockBackend(clock=FakeClock())
        window = MainWindow(backend, start_timer=False)
        self.addCleanup(window.close)
        tab = window.diagnostics
        expected = []
        ids = []

        def check():
            rows = [[tab.log.item(i, j).text() for j in range(1, 5)]
                    for i in range(tab.log.rowCount())]
            self.assertEqual(rows, expected)
            self.assertEqual([r.request_id for _, r, _ in backend.command_log], ids)
            self.assertEqual(len(ids), len(set(ids)))

        def request(status, missing=False, action=backend.estop_reset):
            res = action()
            self.assertEqual(res.status, status, res.reason)
            ids.append(res.request_id)
            _, logged, args = backend.command_log[-1]
            self.assertEqual(logged, res)
            if not missing:
                expected.append([res.request_id, res.command, status.value,
                                 (args + " " + res.reason).strip()])
            check()
            return res.reason

        def deliver(*messages):
            for message in messages:
                backend._msg(message)
                expected.append(["-", "controller", "message", message])
            window.tick()
            check()

        backend.inject_command_timeout()
        request(CommandStatus.TIMED_OUT)
        request(CommandStatus.ACCEPTED)
        deliver("late response", "late response")
        window.units.toggle()
        deliver("late response")
        backend.inject_stale(True)
        deliver("sample stale")
        self.assertIn("stale", request(CommandStatus.REJECTED).lower())
        backend.disconnect()
        deliver("link lost")
        for _ in range(3):
            deliver()
        self.assertIn("not connected", request(CommandStatus.REJECTED).lower())
        backend.inject_stale(False)
        backend.reconnect()
        deliver()
        # Fail after some cells were painted. No partial row or request replay.
        original = tab.log.setItem

        def fail_detail(row, column, item):
            if column == 4:
                raise RuntimeError("injected detail paint failure")
            original(row, column, item)

        with patch.object(tab.log, "setItem", fail_detail):
            request(CommandStatus.ACCEPTED, missing=True, action=backend.estop)
            self.assertIn(ids[-1], tab.log_warning.text())
            backend._msg("lost detail")
            deliver()
        deliver("visible again")
        self.assertFalse(tab.log_warning.isHidden())
        self.assertIn("Missing rows: 2", tab.log_warning.text())
        request(CommandStatus.ACCEPTED)
        deliver()
        self.assertEqual(len(ids), 6)
        self.assertEqual(tab.log.rowCount(), 11)

    def test_command_log(self):
        backend = MockBackend()
        backend.add_log_listener(self.tab.add_command)
        rejected = backend.mdi("G20")
        backend.inject_command_timeout()
        timeout = backend.estop_reset()
        accepted = backend.estop_reset()
        self.assertEqual([rejected.status, timeout.status, accepted.status],
                         [CommandStatus.REJECTED, CommandStatus.TIMED_OUT, CommandStatus.ACCEPTED])
        backend.disconnect()
        backend.reconnect()
        self.tab.update_snapshot(backend.poll())
        rows = backend.command_log
        self.assertEqual(len(rows), 3)
        self.assertEqual(len({res.request_id for _, res, _ in rows}), 3)
        self.assertEqual(self.tab.log.rowCount(), 3)
        self.assertIn("G20", rows[0][2])
        for i, (_, res, args) in enumerate(rows):
            actual = [self.tab.log.item(i, c).text() for c in range(1, 5)]
            self.assertEqual(actual, [res.request_id, res.command, res.status.value,
                                      (args + " " + res.reason).strip()])

    def test_command_burst_across_link_cycles(self):
        backend = MockBackend()
        observed = []
        expected = []
        log = self.tab.log

        def broken(result, args):
            if len(observed) % 100 == 0:
                raise RuntimeError("observer failure")

        backend.add_log_listener(broken)
        backend.add_log_listener(self.tab.add_command)
        backend.add_log_listener(lambda result, args: observed.append((result, args)))
        with self.assertLogs("machine.interface", level="ERROR") as errors:
            for cycle in range(10):
                backend.disconnect()
                for n in range(100):
                    if n == 50:
                        backend.reconnect()
                    result = backend.mdi("G20")
                    self.assertEqual(result.status, CommandStatus.REJECTED)
                    self.assertEqual(observed[-1][0], result)
                    expected.append([result.request_id, result.command, result.status.value,
                                     (observed[-1][1] + " " + result.reason).strip()])
                self.tab.add_controller_message("repeated controller detail")
                expected.append(["-", "controller", "message", "repeated controller detail"])
                self.tab.update_snapshot(backend.poll())
                QApplication.processEvents()
        self.assertEqual(len(errors.records), 10)
        self.assertEqual(len({r.request_id for r, _ in observed}), 1000)
        self.assertEqual([(r, a) for _, r, a in backend.command_log], observed)
        self.assertEqual(log.rowCount(), len(expected))
        for i, fields in enumerate(expected):
            self.assertEqual([log.item(i, c).text() for c in range(1, 5)], fields)

    def test_interrupted_snapshot(self):
        tab = self.tab
        snap = replace(MockBackend().snapshot, diagnostics={"O00": Diagnostic(True, False, "")})
        row = tab._row["O00"]

        def reading(snapshot):
            tab.update_snapshot(snapshot)
            return tuple(tab.table.item(row, c).text() for c in (4, 5))

        self.assertEqual(reading(snap), ("ON", "off"))
        self.assertEqual(reading(replace(snap, diagnostics={})), ("", "--"))
        self.assertEqual(reading(replace(snap, freshness=Freshness.STALE))[1], "stale: off")
        self.assertEqual(reading(replace(snap, connected=False)), ("", "--"))
        for r in range(tab.table.rowCount()):
            self.assertEqual(tab.table.item(r, 4).text(), "")
            self.assertEqual(tab.table.item(r, 5).text(), "--")
        self.assertEqual(tab.hal.rowCount(), 0)
        self.assertEqual(reading(snap), ("ON", "off"))
        self.assertEqual(tab.log.rowCount(), 0)

    def test_full_register_recovery(self):
        tab = self.tab
        snap = MockBackend().snapshot
        # Populate even the direction rows omitted by the mock. These values
        # exercise display transitions only, never a machine binding.
        data = dict(snap.diagnostics)
        for i, sid in enumerate(("M02", "M04", "M06")):
            data[sid] = Diagnostic(bool(i), None, "")
        pins = (HalPin("sample-zero", "s32", "in", True, 0),
                HalPin("sample-unlinked", "bit", "in", False, True))
        panel = replace(snap.panel, knob_detent=2, knob_state="ok",
                        wheel_counts=(-12, 0, 18), start_pressed=True)
        snap = replace(snap, diagnostics=data, panel=panel, hal_pins=pins)

        def read(sample):
            tab.update_snapshot(sample)
            values = {sid: tuple(tab.table.item(row, c).text() for c in (4, 5))
                      for sid, row in tab._row.items()}
            raw = [tab.hal.item(r, 4).text() for r in range(tab.hal.rowCount())]
            return values, raw

        values, raw = read(snap)
        self.assertEqual(len(values), 39)
        self.assertEqual([sid for sid, pair in values.items()
                          if all(v in ("", "--") for v in pair)], [])
        self.assertEqual(raw, ["0", "--"])
        self.assertEqual(values["P00"], ("", "-12 counts"))
        self.assertEqual(values["I10"], ("", "pressed"))
        self.assertEqual(values["M02"], ("off", "--"))
        stale = {sid: tuple(v if v in ("", "--") else "stale: " + v for v in pair)
                 for sid, pair in values.items()}
        empty = {sid: ("", "--") for sid in values}
        for loss in (replace(snap, freshness=Freshness.MISSING),
                     replace(snap, connected=False)):
            self.assertEqual(read(replace(snap, freshness=Freshness.STALE)),
                             (stale, ["stale: 0", "--"]))
            self.assertEqual(read(loss), (empty, []))
            self.assertEqual(read(snap), (values, raw))

    def test_feedback(self):
        tab = self.tab
        snap = MockBackend().snapshot
        row = tab._row["O00"]

        def values():
            return tuple(tab.table.item(row, c).text() for c in (4, 5))

        tab.update_snapshot(replace(snap, diagnostics={"O00": Diagnostic(True, False, "")}))
        self.assertEqual(values(), ("ON", "off"))
        tab.update_snapshot(replace(snap, diagnostics={"O00": Diagnostic(False, None, "")}))
        self.assertEqual(values(), ("off", "--"))


if __name__ == "__main__":
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path.insert(0, str(Path(sys.argv.pop(1)).resolve()))
    from PyQt5.QtWidgets import QApplication, QTableWidget
    from gui.main_window import MainWindow
    from tests.conftest import FakeClock
    from gui.setup.diagnostics_tab import DiagnosticsTab
    from machine.interface import CommandStatus, Diagnostic, Freshness, HalPin
    from machine.mock_backend import MockBackend

    app = QApplication([])
    with tempfile.TemporaryDirectory() as staging:
        tempfile.tempdir = staging
        unittest.main()
