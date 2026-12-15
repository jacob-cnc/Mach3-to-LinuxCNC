"""P4.8 offline only. Pass a trusted GUI source tree, never a running profile."""
import os
from dataclasses import replace
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Diagnostics(unittest.TestCase):
    def setUp(self):
        self.tab = DiagnosticsTab()
        self.addCleanup(self.tab.close)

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
    from gui.setup.diagnostics_tab import DiagnosticsTab
    from machine.interface import Diagnostic
    from machine.mock_backend import MockBackend

    app = QApplication([])
    unittest.main()
