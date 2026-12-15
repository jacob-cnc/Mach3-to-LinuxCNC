"""Operator-initiated replacement of an unsaved buffer."""
import pytest

from gui.edit.edit_tab import QFileDialog
from tests.gui.test_source_revision import opened  # noqa: F401


@pytest.mark.parametrize("action", ["open", "reload"])
def test_keep_then_discard(opened, monkeypatch, action):
    ed, source = opened
    target = source if action == "reload" else source.with_name("export.ngc")
    target.write_bytes(b"G21\nM2\n")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(target), ""))
    ed.editor.insertPlainText("(draft)\n")
    original = ed.text()
    ed.buttons[action].click()
    assert ed.text() == original
    assert ed.path == str(source)
    assert not ed.draft_bar.isHidden()
    ed.keep_draft.click()
    assert ed.draft_bar.isHidden()
    assert ed.text() == original
    ed.buttons[action].click()
    ed.discard_draft.click()
    assert ed.path == str(target)
    assert ed.text() == "G21\nM2\n"
    assert ed.draft_bar.isHidden()
    assert not ed.backend.command_log


@pytest.mark.parametrize("change", ["typing", "save_as", "cancel", "undo"])
def test_cancel_stale_replacement(opened, monkeypatch, change):
    ed, source = opened
    ed.editor.insertPlainText("(draft)\n")
    ed.buttons["reload"].click()
    assert ed.text().startswith("(draft)")
    if change == "typing":
        ed.editor.insertPlainText("extra")
    elif change == "save_as":
        assert ed.save_to(str(source.with_name("copy.ngc")))
    elif change == "cancel":
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: ("", ""))
        ed.buttons["open"].click()
    else:
        ed.editor.undo()
    assert ed.draft_bar.isHidden()
    before = ed.text(), ed.path
    ed.discard_draft.click()
    assert (ed.text(), ed.path) == before
    assert not ed.backend.command_log


def test_missing_target_preserves_unsaved_buffer(opened):
    ed, source = opened
    ed.editor.insertPlainText("(draft)\n")
    ed.buttons["reload"].click()
    source.unlink()
    ed.discard_draft.click()
    assert ed.text().startswith("(draft)")
    assert ed.editor.document().isUndoAvailable()
    assert not ed.backend.command_log
