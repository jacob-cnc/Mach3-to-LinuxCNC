from types import SimpleNamespace

from gui.tools.tools_tab import ToolsTab
from gui.unit_state import UnitState
from tests.backend.test_tool_file_guard import table  # noqa: F401


def test_warn_before_edit_and_clear_on_readback(table, qtbot):
    backend, path, calls = table
    tab = ToolsTab(backend, UnitState())
    qtbot.addWidget(tab)
    tab.update_snapshot(backend.poll())
    assert tab.source_warning.isHidden()
    path.write_text("T1 P9 D0.5 Z2 ;updated\n")
    backend._file_cache.clear()
    tab.update_snapshot(backend.poll())
    assert not tab.source_warning.isHidden()
    assert "T1" in tab.source_warning.text()
    assert "controller" in tab.source_warning.text()
    assert "file" in tab.source_warning.text()
    assert tab.editor_entry().z_offset_in == 1.0
    backend._stat.tool_table = [SimpleNamespace(id=1, zoffset=2.0, diameter=0.5)]
    tab.update_snapshot(backend.poll())
    assert tab.source_warning.isHidden()
    assert not calls


def test_missing_controller_tool_and_missing_file(table, qtbot):
    backend, path, calls = table
    tab = ToolsTab(backend, UnitState())
    qtbot.addWidget(tab)
    backend._stat.tool_table = []
    tab.update_snapshot(backend.poll())
    assert "T1" in tab.source_warning.text()
    path.unlink()
    tab.update_snapshot(backend.poll())
    assert "unavailable" in tab.source_warning.text()
    assert not calls
