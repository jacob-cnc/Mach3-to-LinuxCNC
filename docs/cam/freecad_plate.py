"""Run with FreeCADCmd, private user settings and PLATE_DIR / PLATE_OUT."""
import math
import os
from pathlib import Path
import time
import traceback

import FreeCAD as App
import Part
import importDXF

SRC = Path(os.environ["PLATE_DIR"])
OUT = Path(os.environ["PLATE_OUT"])
V = App.Vector


def feature(doc, name, shape):
    obj = doc.addObject("Part::Feature", name)
    obj.Shape = shape
    return obj


def subtract(doc, base, name, face, depth):
    region = feature(doc, name + "Region", face)
    tool = doc.addObject("Part::Extrusion", name + "Depth")
    tool.Base = region
    tool.DirMode = "Custom"
    tool.Dir = V(0, 0, -1)
    tool.LengthFwd = depth
    tool.Solid = True
    result = doc.addObject("Part::Cut", name)
    result.Base, result.Tool = base, tool
    doc.recompute()
    for obj in (base, region, tool):
        obj.Visibility = False
    return result


def trial(unit, report):
    start = time.perf_counter()
    settings = App.ParamGet("User parameter:BaseApp/Preferences/Mod/Draft")
    settings.SetFloat("dxfScaling", 25.4 if unit == "inch" else 1.0)
    drawing = App.newDocument("Imported")
    importDXF.insert(str(SRC / ("plate-" + unit + ".dxf")), drawing.Name)
    drawing.recompute()
    edges = [e for obj in drawing.Objects if hasattr(obj, "Shape") for e in obj.Shape.Edges]
    wires = sorted((Part.Wire(g) for g in Part.sortEdges(edges)),
                   key=lambda w: -w.BoundBox.XLength)
    assert len(wires) == 6 and all(w.isClosed() for w in wires)
    profile, pocket, *holes = wires
    assert math.isclose(profile.BoundBox.XLength, 76.2)
    doc = App.newDocument("Plate")
    stock = feature(doc, "Stock", Part.makeBox(88.9, 63.5, 12.7, V(-44.45, -31.75, -12.7)))
    part = subtract(doc, stock, "Pocket", Part.Face(pocket), 3.175)
    drills = Part.makeCompound([Part.Face(h) for h in holes])
    part = subtract(doc, part, "Drill", drills, 6.35)
    # Slot swept by a 3.175 mm cutter tangent to the outside profile.
    outer = profile.makeOffset2D(3.175)
    ring = Part.Face(outer).cut(Part.Face(profile))
    part = subtract(doc, part, "Contour", ring, 3.175)
    App.closeDocument(drawing.Name)
    area = 38.1 * 19.05 - (4 - math.pi) * 3.175**2
    perimeter = 2 * (76.2 + 50.8 - 4 * 6.35) + 2 * math.pi * 6.35
    slot_area = perimeter * 3.175 + math.pi * 3.175**2
    fixed = 88.9 * 63.5 * 12.7 - 4 * math.pi * 3.175**2 * 6.35 - slot_area * 3.175
    for version, depth in enumerate((3.175, 3.81), 1):
        if version == 2:
            start = time.perf_counter()
            doc.PocketDepth.LengthFwd = depth
            doc.recompute()
        filename = OUT / f"plate-{unit}-v{version}.FCStd"
        doc.saveAs(str(filename))
        App.closeDocument(doc.Name)
        doc = App.openDocument(str(filename))
        doc.recompute()
        shape = doc.Contour.Shape
        print(filename.name, round(time.perf_counter() - start, 3), shape.Volume, file=report)
        assert shape.isValid() and len(shape.Solids) == 1
        assert math.isclose(shape.Volume, fixed - area * depth, abs_tol=1e-5)
        assert math.isclose(doc.PocketDepth.Shape.BoundBox.ZMin, -depth)
        assert math.isclose(doc.ContourDepth.Shape.BoundBox.ZMin, -3.175)
        assert len(doc.DrillDepth.Shape.Solids) == 4
        for x in (-28.575, 28.575):
            for y in (-15.875, 15.875):
                assert not shape.isInside(V(x, y, -6.34), 1e-6, False)
                assert shape.isInside(V(x, y, -6.36), 1e-6, False)
    App.closeDocument(doc.Name)


with (OUT / "build-report.txt").open("w") as report:
    try:
        for unit in ("mm", "inch"):
            trial(unit, report)
        print("PASS", file=report)
    except Exception:
        traceback.print_exc(file=report)
        raise
