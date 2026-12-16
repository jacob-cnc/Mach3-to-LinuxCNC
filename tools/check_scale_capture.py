"""Offline F09 round trip. Requires a trusted GUI export and PyQt5."""
import csv
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from import_scale_log import intervals
from scale_review import RAW_FIELDS, evaluate

if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    sys.path.insert(0, str(Path(sys.argv[1]).resolve(strict=True)))
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PyQt5.QtWidgets import QApplication
    from gui.setup.diagnostics_tab import DiagnosticsTab
    from machine.interface import MachineSnapshot, HalPin, Freshness, OperatingMode

    app = QApplication([])
    tab = DiagnosticsTab()
    counts = [0, -15, 27]
    sequence = iter(range(1, 100))

    def sample():
        n = next(sequence)
        pins = tuple(HalPin(f"{a}-scale-counts", "S32", "IN", True, v)
                     for a, v in zip("xyz", counts))
        trip = HalPin("mesa-link-trip", "BIT", "IN", True, False)
        tab.update_snapshot(MachineSnapshot(mode=OperatingMode.LIVE, connected=True,
                            freshness=Freshness.FRESH, sequence=n, timestamp=n / 10,
                            hal_pins=(*pins, trip)))

    sample()
    labels = []
    for i, axis in enumerate("XYZ"):
        for phase, mm in zip(("rest", "positive", "negative"), (0, 10, -10)):
            labels.append([axis, phase, mm])
            tab.capture.click()
            sample()
            counts[i] += mm * (200, -200, 800)[i]
            tab.capture.click()
            sample()
    with TemporaryDirectory() as tmp, patch.object(Path, "home", return_value=Path(tmp)):
        tab.save_log.click()
        log, = Path(tmp).rglob("*.json")
        raw = log.read_bytes()
    rows = intervals(raw)
    assert len(rows) == 9 and all(row[:3] == ["", "", ""] for row in rows)
    sheet = io.StringIO()
    writer = csv.writer(sheet)
    writer.writerow(RAW_FIELDS)
    for label, row in zip(labels, rows):
        writer.writerow(label + row[3:])
    sheet.seek(0)
    result = evaluate(sheet, 0)
    assert [result[a]["candidate_counts_per_inch"] for a in "XYZ"] == [5080, -5080, 20320]
    for change in ({"missing_rows": 1}, {"mode_at_export": "offline"},
                   {"rows": json.loads(raw)["rows"][::-1]}):
        try:
            intervals(json.dumps(dict(json.loads(raw), **change)).encode())
        except ValueError:
            continue
        raise AssertionError(change)
    print("Nine synthetic pairs matched signed scales. Incomplete, offline and reordered logs refused.")
