"""P8.6 source revision ownership, independent of staged-file verification."""
import os

import pytest

from gui.edit.edit_tab import EditTab
from gui.unit_state import UnitState
from machine.mock_backend import MockBackend


@pytest.fixture
def opened(qtbot, tmp_path):
    ed = EditTab(MockBackend(), UnitState())
    qtbot.addWidget(ed)
    path = tmp_path / "source.ngc"
    path.write_bytes(b"G20\nM2\n")
    assert ed.open_file(str(path))
    return ed, path


@pytest.mark.parametrize("replacement", [b"G21\nM2\n", b"G20\r\nM2\r\n", None])
def test_save_preserves_external_revision_and_local_edit(opened, replacement):
    ed, path = opened
    ed.editor.insertPlainText("(local)\n")
    if replacement is None:
        path.unlink()
    else:
        path.write_bytes(replacement)
    assert not ed.save()
    assert (path.read_bytes() if path.exists() else None) == replacement
    assert ed.path == str(path) and ed.text().startswith("(local)")
    copy = path.with_name("copy.ngc")
    assert ed.save_to(str(copy))
    assert copy.read_text().startswith("(local)")
    ed.editor.insertPlainText("(second)\n")
    assert ed.save() and ed.load_to_controller().ok


def test_equivalent_text_different_bytes_needs_reload(opened):
    ed, path = opened
    path.write_bytes(b"G20\r\nM2\r\n")
    assert ed.load_to_controller() is None
    ed.reload()
    assert ed.load_to_controller().ok


def test_save_as_cannot_overwrite_separate_existing_job(opened):
    ed, path = opened
    other = path.with_name("other.ngc")
    other.write_bytes(b"other")
    assert not ed.save_to(str(other))
    assert other.read_bytes() == b"other" and ed.path == str(path)


def test_open_staged_snapshot_is_read_only(opened, tmp_path, monkeypatch):
    from gui import program_gate
    monkeypatch.setattr(program_gate.tempfile, "tempdir", str(tmp_path))
    ed, path = opened
    assert ed.load_to_controller().ok
    staged = ed.gate.loaded.path
    os.chmod(staged, 0o644)
    assert ed.open_file(staged)
    ed.editor.insertPlainText("(local)\n")
    assert not ed.save()
    with open(staged, "rb") as f:
        assert f.read() == path.read_bytes()


def test_failed_commit_preserves_original(opened, monkeypatch):
    ed, path = opened
    ed.editor.insertPlainText("(new)\n")

    def fail(*args):
        raise OSError("commit failed")

    monkeypatch.setattr(os, "replace", fail)
    assert not ed.save()
    assert path.read_bytes() == b"G20\nM2\n"
    assert ed.text().startswith("(new)")
    assert list(path.parent.iterdir()) == [path]


def test_change_during_save_is_preserved(opened, monkeypatch):
    from pathlib import Path
    ed, path = opened
    ed.editor.insertPlainText("(new)\n")
    read = Path.read_bytes
    changed = False

    def regenerate(self):
        nonlocal changed
        data = read(self)
        if self == path and not changed:
            changed = True
            path.write_bytes(b"G21\nM2\n")
        return data

    monkeypatch.setattr(Path, "read_bytes", regenerate)
    assert not ed.save()
    assert path.read_bytes() == b"G21\nM2\n"
    assert ed.text().startswith("(new)")
    assert list(path.parent.iterdir()) == [path]


@pytest.mark.parametrize("raw", [b"G20\nM2\n", b"G20\r\nM2\r\n", b"(caf\xe9)\rG20\nM2"])
def test_unchanged_save_and_copy_keep_cam_bytes(opened, raw, monkeypatch):
    ed, path = opened
    path.write_bytes(raw)
    assert ed.open_file(str(path))
    assert ed.save()
    assert path.read_bytes() == raw
    copy = path.with_name("duplicate.ngc")
    assert ed.save_to(str(copy))
    assert copy.read_bytes() == raw
    monkeypatch.setattr(os, "replace", lambda *args: pytest.fail("unnecessary rewrite"))
    assert ed.save()


def test_unchanged_editor_refuses_regenerated_source(opened):
    ed, path = opened
    path.write_bytes(b"G21\nM2\n")
    assert not ed.save()
    assert path.read_bytes() == b"G21\nM2\n"
