import json

from gui.setup import diagnostics_tab as diag


def test_drawing_selection(qtbot, monkeypatch, tmp_path):
    path = tmp_path / "wiring.json"
    monkeypatch.setattr(diag, "WIRING", path)
    assert not diag._drawing_traces()
    path.write_text("{")
    assert not diag._drawing_traces()
    path.write_text(json.dumps({"revision": "J", "signals": {
        "M01": {"signal": "x-step", "text": "E04 HOLD"},
        "M02": {"signal": "wrong", "text": "stale"},
    }}))
    tab = diag.DiagnosticsTab()
    qtbot.addWidget(tab)
    tab.table.setCurrentCell(tab._row["M01"], 0)
    assert tab.wiring.isReadOnly() and not tab.wiring.isHidden()
    assert "E04 HOLD" in tab.wiring.toPlainText()
    tab.table.setCurrentCell(tab._row["M02"], 0)
    assert tab.wiring.isHidden() and not tab.wiring.toPlainText()
