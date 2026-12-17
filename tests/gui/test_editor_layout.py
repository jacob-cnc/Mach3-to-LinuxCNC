"""P8.5 display preferences stay separate from machine and job state."""
import pytest
from PyQt5.QtCore import QSettings

from gui.edit import edit_tab
from gui.unit_state import UnitState
from machine.mock_backend import MockBackend


@pytest.fixture
def layout(qtbot, tmp_path, monkeypatch):
    path = str(tmp_path / "layout.ini")

    class LocalSettings(QSettings):
        def __init__(self, *args):
            super().__init__(path, QSettings.IniFormat, args[-1])

    monkeypatch.setattr(edit_tab, "QSettings", LocalSettings)

    # qtbot.addWidget keeps only a weak reference. Hold the tabs here until
    # teardown: on Python 3.13 a shown tab collected at the end of a test was
    # painted half-freed and crashed the run (ViewBox/AxisItem deleted).
    opened = []

    def open_editor():
        tab = edit_tab.EditTab(MockBackend(), UnitState())
        opened.append(tab)
        qtbot.addWidget(tab)
        tab.resize(1650, 800)
        tab.show()
        return tab

    yield open_editor, path
    for tab in opened:
        tab.close()


def test_restart_keeps_only_layout(layout):
    open_editor, path = layout
    first = open_editor()
    first.set_text("G21\nM2")
    first.units.toggle()
    first.split.moveSplitter(1000, 1)
    first._layout_settings.sync()
    stored = QSettings(path, QSettings.IniFormat)
    assert stored.allKeys() == ["editorPercent"]
    percent = int(stored.value("editorPercent"))
    assert 58 <= percent <= 66
    first.close()
    second = open_editor()
    left, right = second.split.sizes()
    assert abs(100 * left / (left + right) - percent) < 2
    assert not second.units.is_metric and not second.text() and not second.path
    assert not second.gate.loaded
    assert not first.backend.command_log and not second.backend.command_log


@pytest.mark.parametrize("bad", ["broken", 0, 100])
def test_invalid_preference_restores_default(layout, bad):
    open_editor, path = layout
    settings = QSettings(path, QSettings.IniFormat)
    settings.setValue("editorPercent", bad)
    settings.sync()
    left, right = open_editor().split.sizes()
    assert abs(left / (left + right) - 0.52) < 0.02
