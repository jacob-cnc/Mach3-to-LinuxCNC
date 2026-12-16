"""Offline benchmark only. Requires the isolated parser fix in README.md."""
from io import StringIO
from pathlib import Path
from time import perf_counter
from pycam.Exporters.GCodeExporter import GCodeGenerator
from pycam_plate import outlines, check

ROOT = Path(__file__).with_name("pycam-samples")


def post(unit, s, depth):
    shapes = sorted(outlines(unit), key=lambda p: abs(p.get_area()))
    holes = sorted(((p.minx+p.maxx)/2, (p.miny+p.maxy)/2) for p in shapes[:4])
    pocket, profile = shapes[4:]
    radius = s / 16
    safe = s / 4
    inner, = pocket.get_offset_polygons(radius)
    outer, = profile.get_offset_polygons(-radius)
    stream = StringIO()
    gen = GCodeGenerator(stream, metric_units=unit == "mm", safety_height=safe,
                         comment="OFFLINE COMPARISON ONLY - NO MACHINE USE")
    gen.set_speed(10*s, 1000)

    def ring(p, z):
        if not p.is_closed:
            raise ValueError("open offset")
        points = p.get_points()
        i = min(range(len(points)), key=lambda j: tuple(round(v, 8) for v in points[j]))
        points = points[i:] + points[:i]
        return [(x, y, z) for x, y, _ in points + points[:1]]

    def path(points):
        x, y, _ = points[0]
        return [((x, y, safe), True)] + [(pt, False) for pt in points]

    # Fixture-specific raster stays inside the radiused ends.
    raster = []
    for i in range(11):
        y = inner.miny + (inner.maxy-inner.miny)*i/10
        ends = (inner.minx+radius, inner.maxx-radius)
        raster.extend((x, y, -depth*s) for x in (ends[::-1] if i%2 else ends))
    gen.add_moves(path(raster + ring(inner, -depth*s)), 1, "POCKET")
    drill = []
    for x, y in holes:
        drill.extend(path([(x, y, -s/4)]))
        drill.append(((x, y, safe), True))
    gen.add_moves(drill, 2, "DRILL")
    gen.add_moves(path(ring(outer, -s/8)), 1, "PROFILE")
    gen.finish()
    return stream.getvalue()


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True)
    for unit, scale in (("inch", 1), ("mm", 25.4)):
        check(unit, scale)
        for version, depth in enumerate((.125, .150), 1):
            start = perf_counter()
            result = post(unit, scale, depth)
            target = ROOT / f"{unit}-v{version}.txt"
            target.write_bytes(result.encode("ascii"))
            print(target.name, round(perf_counter()-start, 4))
            if version == 1:
                original = result
            elif original.split(";DRILL")[-1] != result.split(";DRILL")[-1]:
                raise ValueError("drill or profile changed")
