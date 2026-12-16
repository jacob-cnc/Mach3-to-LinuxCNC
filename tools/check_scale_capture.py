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
    tagged = "--labels" in sys.argv[2:]
    labels = []
    for i, axis in enumerate("XYZ"):
        for phase, mm in zip(("rest", "positive", "negative"), (0, 10, -10)):
            labels.append([axis, phase, mm])
            if tagged:
                assert tab.capture_label.currentIndex() == 0
                tab.capture_label.setCurrentText(f"{axis} {phase}")
            tab.capture.click()
            sample()
            if tagged:
                assert not tab.capture_label.isEnabled()
            counts[i] += mm * (200, -200, 800)[i]
            tab.capture.click()
            sample()
    with TemporaryDirectory() as tmp, patch.object(Path, "home", return_value=Path(tmp)):
        tab.save_log.click()
        log, = Path(tmp).rglob("*.json")
        raw = log.read_bytes()
    rows = intervals(raw)
    assert len(rows) == 9
    for row, label in zip(rows, labels):
        assert row[:3] == (label[:2] + [""] if tagged else ["", "", ""])
    sheet = io.StringIO()
    writer = csv.writer(sheet)
    writer.writerow(RAW_FIELDS)
    for label, row in zip(labels, rows):
        writer.writerow(label + row[3:])
    sheet.seek(0)
    result = evaluate(sheet, 0, raw)
    # Preserve each delta but shift both endpoints. Pitch alone cannot catch it.
    edited = list(csv.reader(io.StringIO(sheet.getvalue())))
    for column in (3, 6):
        edited[2][column] = str(int(edited[2][column]) + 1)
    shifted = io.StringIO()
    csv.writer(shifted).writerows(edited)
    original = sheet.getvalue()
    if tagged:
        try:
            evaluate(io.StringIO(original.replace("X,rest", "Y,rest", 1)), 0, raw)
        except ValueError as exc:
            assert "differs from log" in str(exc)
        else:
            raise AssertionError("Accepted changed label")
    reused = original.replace(rows[3][-1], rows[0][-1])
    for text, log, message in ((original, None, "--log"),
                               (original, raw + b" ", "Unknown"),
                               (shifted.getvalue(), raw, "differ"),
                               (reused, raw, "reused")):
        try:
            evaluate(io.StringIO(text), 0, log)
        except ValueError as exc:
            assert message in str(exc), exc
            continue
        raise AssertionError(message)
    assert all(result[a]["log_endpoints_matched"] for a in "XYZ")
    assert [result[a]["candidate_counts_per_inch"] for a in "XYZ"] == [5080, -5080, 20320]
    for change in ({"missing_rows": 1}, {"mode_at_export": "offline"},
                   {"rows": json.loads(raw)["rows"][::-1]}):
        try:
            intervals(json.dumps(dict(json.loads(raw), **change)).encode())
        except ValueError:
            continue
        raise AssertionError(change)
    print("Nine synthetic pairs matched signed scales. Log identity, unique rows and endpoint checks passed.")
