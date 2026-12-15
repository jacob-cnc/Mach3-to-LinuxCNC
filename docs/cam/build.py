"""Build the two unitless R12 exchange drawings for the offline P4.6 trial."""
from pathlib import Path
from decimal import Decimal

ROOT = Path(__file__).resolve().parent


def drawing(scale):
    records = []

    def put(*pairs):
        records.extend(str(v) for v in pairs)

    def dim(value):
        return format(Decimal(value) * Decimal(scale) / 1000, "f")

    put(0, "SECTION", 2, "HEADER", 9, "$ACADVER", 1, "AC1009", 0, "ENDSEC")
    put(0, "SECTION", 2, "TABLES", 0, "TABLE", 2, "LTYPE", 70, 1)
    put(0, "LTYPE", 2, "CONTINUOUS", 70, 0, 3, "Solid", 72, 65, 73, 0, 40, 0, 0, "ENDTAB")
    put(0, "TABLE", 2, "LAYER", 70, 4)
    for layer, color in [("0", 7), ("PROFILE", 5), ("POCKET", 3), ("DRILL", 1)]:
        put(0, "LAYER", 2, layer, 70, 0, 62, color, 6, "CONTINUOUS")
    put(0, "ENDTAB", 0, "ENDSEC", 0, "SECTION", 2, "ENTITIES")

    def line(layer, x, y, u, v):
        put(0, "LINE", 8, layer, 10, dim(x), 20, dim(y), 30, 0, 11, dim(u), 21, dim(v), 31, 0)

    for layer, x, y, r in [("PROFILE", 1500, 1000, 250), ("POCKET", 750, 375, 125)]:
        for sign in (-1, 1):
            line(layer, -x+r, sign*y, x-r, sign*y)
            line(layer, sign*x, -y+r, sign*x, y-r)
        for start, sx, sy in [(0, 1, 1), (90, -1, 1), (180, -1, -1), (270, 1, -1)]:
            put(0, "ARC", 8, layer, 10, dim(sx*(x-r)), 20, dim(sy*(y-r)),
                30, 0, 40, dim(r), 50, start, 51, start+90)
    for x in (-1125, 1125):
        for y in (-625, 625):
            put(0, "CIRCLE", 8, "DRILL", 10, dim(x), 20, dim(y), 30, 0, 40, dim(125))
    put(0, "ENDSEC", 0, "EOF")
    return "\n".join(records) + "\n"


if __name__ == "__main__":
    for suffix, scale in [("inch", "1"), ("mm", "25.4")]:
        (ROOT / f"plate-{suffix}.dxf").write_bytes(drawing(scale).encode("ascii"))
