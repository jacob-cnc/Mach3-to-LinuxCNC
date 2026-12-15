"""Run in a fresh FreeCAD bundled Python process with QT_QPA_PLATFORM=offscreen."""
import os
from pathlib import Path as File
from tempfile import TemporaryDirectory

import FreeCAD  # initializes the bundled PySide compatibility module
from PySide.QtWidgets import QApplication
from Path.Main.Gui.Editor import CodeEditor


def trial():
    app = QApplication.instance() or QApplication([])
    samples = sorted(File(os.environ["PLATE_DIR"]).glob("plate-*.txt"))
    assert len(samples) == 8
    with TemporaryDirectory() as tmp:
        for sample in samples:
            raw = sample.read_bytes()
            original = sample.read_text(encoding="utf8")
            editor = CodeEditor()
            assert not editor.isReadOnly()
            editor.setPlainText(original)
            note = "(offline revision review)\n"
            editor.insertPlainText(note)
            assert editor.toPlainText() == note + original
            editor.undo()
            assert editor.toPlainText() == original
            editor.redo()
            copy = File(tmp) / sample.name
            copy.write_text(editor.toPlainText(), encoding="utf8")
            reopened = CodeEditor()
            reopened.setPlainText(copy.read_text(encoding="utf8"))
            assert reopened.toPlainText() == note + original
            assert sample.read_bytes() == raw
            editor.close()
            reopened.close()
            app.processEvents()
    print("Native CAM editor widget passed", len(samples), "samples")


trial()
