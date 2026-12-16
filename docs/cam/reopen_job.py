"""FreeCAD 26.3 offline CAM revision rehearsal. Use a new PLATE_OUT folder."""
from time import perf_counter

from freecad_job import App, OUT, SRC, PROFILE, build, exports
from PySide.QtWidgets import QApplication
from Path.Main.Gui.Editor import CodeEditor


def revise(unit):
    base = OUT / f"plate-{unit}-v1-job.FCStd"
    stem = f"plate-{unit}-v2"
    path = OUT / (stem + "-job.FCStd")
    start = perf_counter()
    doc = App.openDocument(str(base))
    # This pocket uses the model face. Changing FinalDepth alone lost pass two.
    doc.PocketDepth.LengthFwd = 3.81
    doc.recompute()
    doc.TrialPocket.FinalDepth = -3.81
    doc.recompute()
    doc.saveAs(str(path))
    App.closeDocument(doc.Name)
    doc = App.openDocument(str(path))
    for op in (doc.TrialPocket, doc.Holes, doc.Outside):
        op.touch()
    doc.recompute()
    for op, depth in [(doc.TrialPocket, -3.81), (doc.Holes, -6.35), (doc.Outside, -3.175)]:
        if not op.Path.Commands or abs(op.Path.BoundBox.ZMin - depth) > 0.00001:
            raise ValueError(f"Unexpected depth after reopening {op.Name}")
    for code, text in exports(doc.Job):
        name = f"{stem}-{code}.txt"
        lines = text.splitlines()
        expected = (SRC / "generic" / name).read_text(encoding="utf8").splitlines()
        for i, prefix in [(1, "(Project File: "), (3, "(Output Time: ")]:
            if not lines[i].startswith(prefix) or not lines[i].endswith(")") or ")" in lines[i][:-1]:
                raise ValueError("Unexpected metadata")
            lines[i] = expected[i]
        if lines != expected:
            raise ValueError(f"Post changed after reopening {name}")
        editor = CodeEditor()
        editor.setPlainText(text)
        editor.insertPlainText("(offline revision review)\n")
        copy = OUT / name
        with copy.open("x", encoding="utf8", newline="\n") as f:
            f.write(editor.toPlainText())
        reopened = CodeEditor()
        reopened.setPlainText(copy.read_text(encoding="utf8"))
        if reopened.toPlainText() != "(offline revision review)\n" + text:
            raise ValueError(f"Lost edit in {name}")
        print(name, len(lines), "lines, edit retained")
    App.closeDocument(doc.Name)
    print(unit, round(perf_counter() - start, 3), "seconds")


if __name__ == "__main__":
    if PROFILE != "generic":
        raise ValueError("Set PLATE_PROFILE to generic")
    OUT.mkdir()
    app = QApplication.instance() or QApplication([])
    with (OUT / "build.txt").open("x") as report:
        for model in ("mm", "inch"):
            build(model, 1, report)
            revise(model)
