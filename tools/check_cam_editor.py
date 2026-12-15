"""P4.6 offline CAM editor round trip. Supply a trusted GUI source directory."""
from pathlib import Path
import os
import sys
import tempfile
import unittest

CAM = Path(__file__).resolve().parents[1] / "docs" / "cam"


class EditorReview(unittest.TestCase):
    def test_saved_programs(self):
        paths = sorted((CAM / "freecad/generic").glob("*.txt"))
        self.assertEqual(len(paths), 8)
        pure = sorted((CAM / "purecut/controlled").glob("*.txt"))
        self.assertEqual(len(pure), 4)
        for path in paths + pure:
            with self.subTest(path=path.name), tempfile.TemporaryDirectory() as tmp:
                self.exercise(path, Path(tmp))

    def exercise(self, path, folder):
        backend = MockBackend()
        units = UnitState()
        ed = EditTab(backend, units)
        try:
            source = path.read_bytes()
            original = source.decode("utf-8")
            self.assertTrue(ed.open_file(str(path)))
            self.assertEqual(ed.text(), original)
            ed.build_preview()
            self.assertTrue(ed.preview_current() and ed.preview._segments)
            units.toggle()
            self.assertEqual(ed.text(), original)
            note = "(offline revision review)\n"
            ed.editor.insertPlainText(note)
            self.assertFalse(ed.preview_current())
            self.assertIsNone(ed.load_to_controller())
            ed.editor.undo()
            self.assertEqual(ed.text(), original)
            self.assertFalse(ed.preview_current())
            ed.editor.redo()
            self.assertEqual(ed.text(), note + original)
            copy = folder / "review.ngc"
            self.assertTrue(ed.save_to(str(copy)))
            ed.editor.insertPlainText("(unsaved)\n")
            ed.reload()
            self.assertEqual(ed.text(), note + original)
            self.assertFalse(ed.preview_current())
            ed.build_preview()
            self.assertTrue(ed.preview_current() and ed.preview._segments)
            self.assertFalse(backend.command_log)
            self.assertEqual(path.read_bytes(), source)
            self.assertTrue(scan(ed.text(), {1, 2}).ok)
            self.assertTrue(ed.load_to_controller().ok)
            self.assertEqual(Path(ed.gate.loaded.path).read_bytes(), copy.read_bytes())
            self.assertEqual([r.command for _, r, _ in backend.command_log], ["load_program"])
            copy.write_bytes(source)
            self.assertIsNone(ed.load_to_controller())
            self.assertEqual(len(backend.command_log), 1)
            self.assertEqual(path.read_bytes(), source)
        finally:
            ed.close()
            ed.deleteLater()
            app.processEvents()


if __name__ == "__main__":
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path.insert(0, str(Path(sys.argv.pop(1)).resolve()))
    from PyQt5.QtWidgets import QApplication
    from gui.edit.edit_tab import EditTab
    from gui.unit_state import UnitState
    from machine.mock_backend import MockBackend
    from machine.program_subset import scan

    app = QApplication([])
    with tempfile.TemporaryDirectory() as staging:
        tempfile.tempdir = staging
        unittest.main()
