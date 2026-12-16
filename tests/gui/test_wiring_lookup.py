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


def test_local_finder_requires_matching_traces(qtbot, monkeypatch, tmp_path):
    from hashlib import sha256
    path = tmp_path / "wiring.json"
    finder = tmp_path / "finder.html"
    path.write_bytes(diag.WIRING.read_bytes())
    monkeypatch.setattr(diag, "WIRING", path)
    digest = sha256(path.read_text(encoding="utf8").encode()).hexdigest()
    finder.write_text(f'<meta name="wiring-sha256" content="{digest}">')
    urls = []
    monkeypatch.setattr(diag.QDesktopServices, "openUrl", lambda url: urls.append(url) or True)
    tab = diag.DiagnosticsTab()
    qtbot.addWidget(tab)
    for sid in tab._traces:
        row = tab._row[sid]
        tab.table.setCurrentCell(row, 0)
        tab.table.cellDoubleClicked.emit(row, 0)
        assert urls[-1].fragment() == "signal=" + sid
        assert urls[-1].toLocalFile() == finder.as_posix()
    assert len(urls) == 39
    finder.write_text("older copy")
    tab.table.cellDoubleClicked.emit(tab._row["M01"], 0)
    assert len(urls) == 39
    assert "unavailable" in tab.wiring.toPlainText() and "LSX.4" in tab.wiring.toPlainText()
