"""Build the self-contained 167 viewer from the recorded synthetic fixture."""
from pathlib import Path
import csv
import json
import math
import sys

root = Path(__file__).resolve().parents[1]
with (root / "docs/hardware/loop-167.csv").open(encoding="ascii") as source:
    reader = csv.reader(source)
    columns = ["tick"] + [a + "_" + key for a in "xyz"
                          for key in ("command_in", "feedback_in", "pulse_in", "pid_in_s")]
    if next(reader) != columns:
        raise ValueError("Unexpected trace columns")
    data = []
    for i, row in enumerate(reader):
        values = list(map(float, row))
        if len(row) != 13 or values[0] != i or not all(map(math.isfinite, values)):
            raise ValueError(f"Invalid or missing sample at tick {i}")
        data.append(values[1:])
if len(data) != 1200:
    raise ValueError("Incomplete recording")
template = Path(__file__).with_name("loop_view.html").read_text(encoding="utf8")
with Path(sys.argv[1]).open("x", encoding="utf8") as out:
    out.write(template.replace("/*TRACE*/", json.dumps(data, separators=(",", ":"))))
