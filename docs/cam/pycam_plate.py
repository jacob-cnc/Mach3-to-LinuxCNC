"""Offline P4.6 import experiment for the two centered plate fixtures only."""
from pathlib import Path
from math import isclose
from pycam.Importers.DXFImporter import DXFParser
from pycam.Geometry.Model import ContourModel
from pycam.Geometry.Line import Line


def outlines(unit):
    model = ContourModel()
    with Path(__file__).with_name(f"plate-{unit}.dxf").open("rb") as stream:
        lines = DXFParser(stream).get_model()["lines"]
    for line in lines:
        x, y, _ = line.p1
        a, b, _ = line.p2
        # Match PyCAM's clockwise arcs on these two origin-centered rectangles.
        ends = (line.p1, line.p2)
        if (x == a and x * (b - y) > 0) or (y == b and y * (a - x) < 0):
            ends = ends[::-1]
        model.append(Line(*(tuple(round(v, 10) for v in pt) for pt in ends)))
    polygons = model.get_polygons()
    if len(lines) != 200 or len(polygons) != 6 or not all(p.is_closed for p in polygons):
        raise ValueError(f"{unit} fragmented or missing contours")
    return polygons


def check(unit, scale):
    def bounds(p):
        xs, ys, _ = zip(*p.get_points())
        return (len(xs), min(xs)/scale, min(ys)/scale, max(xs)/scale, max(ys)/scale)

    expected = [(36, -1.5, -1, 1.5, 1), (36, -.75, -.375, .75, .375)]
    expected.extend((32, x-.125, y-.125, x+.125, y+.125)
                    for x in (-1.125, 1.125) for y in (-.625, .625))
    actual = sorted(map(bounds, outlines(unit)))
    for measured, nominal in zip(actual, sorted(expected)):
        if not all(isclose(a, b, rel_tol=0, abs_tol=1e-8) for a, b in zip(measured, nominal)):
            raise ValueError((unit, measured, nominal))
    print(unit, "six closed outlines, 200 segments, bounds match")


if __name__ == "__main__":
    check("inch", 1)
    check("mm", 25.4)

