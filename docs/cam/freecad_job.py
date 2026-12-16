"""Offline FreeCAD 26.3 benchmark only. No machine setup or dispatch."""
import os
import time
import traceback
from pathlib import Path as File

import FreeCAD as App
import Path.Main.Job as Job
import Path.Op.Drilling as Drilling
import Path.Op.Pocket as Pocket
import Path.Op.Profile as Profile
import Path.Tool.Controller as TC
from Machine.models.machine import Machine, OutputUnits
from Path.Post.Processor import PostProcessorFactory
from Path.Tool.toolbit import ToolBit

PROFILE = os.environ.get("PLATE_PROFILE", "stock")
if PROFILE not in ("stock", "precision", "generic"):
    raise ValueError("unknown trial profile")
OUT = File(os.environ["PLATE_OUT"])
SRC = File(os.environ["PLATE_DIR"]) / "freecad"


def build(unit, version, report):
    start = time.perf_counter()
    stem = f"plate-{unit}-v{version}"
    doc = App.openDocument(str(SRC / (stem + ".FCStd")))
    job = Job.Create("Job", [doc.Contour])
    for coord in "XYZ":
        for sign in ("pos", "neg"):
            setattr(job.Stock, "Ext" + coord + sign, 0)
    doc.recompute()
    model = job.Model.Group[0]

    def faces(area, count):
        names = [f"Face{i}" for i, face in enumerate(model.Shape.Faces, 1)
                 if abs(face.Area - area) < 0.01 and face.BoundBox.ZLength < 1e-5]
        if len(names) != count:
            raise ValueError(f"unexpected face count for {area}")
        return [(model, names)]

    mill = job.Tools.Group[0]
    mill.ToolNumber = 1
    mill.Label = "T1 3.175 mm end mill"
    mill.Tool.Diameter = 3.175
    drill = TC.Create("DrillTool", ToolBit.from_shape_id("drill.fcstd").attach_to_doc(doc=doc), 2)
    drill.Label = "T2 6.35 mm drill"
    drill.Tool.Diameter = 6.35
    job.Proxy.addToolController(drill)
    for tc in (mill, drill):
        # Synthetic values for comparing output formats only.
        tc.HorizFeed = "254 mm/min"
        tc.VertFeed = "100 mm/min"
        tc.SpindleSpeed = 1000

    pocket = Pocket.Create("TrialPocket", parentJob=job)
    pocket.ToolController = mill
    pocket.Base = faces(717.152, 1)
    holes = Drilling.Create("Holes", parentJob=job)
    holes.ToolController = drill
    holes.Base = faces(31.669, 4)
    contour = Profile.Create("Outside", parentJob=job)
    contour.ToolController = mill
    contour.Base = faces(2992.518, 1)
    contour.processHoles = False
    contour.processCircles = False
    contour.Side = "Outside"
    depth = doc.PocketDepth.Shape.BoundBox.ZMin
    for op, z in [(pocket, depth), (holes, -6.35), (contour, -3.175)]:
        for key, value in [("StartDepth", 0), ("FinalDepth", z)]:
            op.setExpression(key, None)
            setattr(op, key, value)
        doc.recompute()
        if not op.Path.Commands or abs(op.Path.BoundBox.ZMin - z) > 0.00001:
            raise ValueError(op.Name)
        print(stem, op.Name, len(op.Path.Commands), op.Path.BoundBox, file=report)
    doc.saveAs(str(OUT / (stem + "-job.FCStd")))
    for code, text in exports(job):
        (OUT / f"{stem}-{code}.txt").write_bytes(text.encode("utf8"))
    print(stem, round(time.perf_counter() - start, 3), file=report)
    App.closeDocument(doc.Name)


def exports(job):
    for code, units in (("G21", OutputUnits.METRIC), ("G20", OutputUnits.IMPERIAL)):
        processor = "generic" if PROFILE == "generic" else "linuxcnc"
        post = PostProcessorFactory.get_post_processor(job, processor)
        post._machine = Machine.create_3axis_config()
        post._machine.output.units = units
        if PROFILE != "stock":
            post.apply_configuration_bundle()
            post._bundle_applied = True
            post.values.update(AXIS_PRECISION=6, FEED_PRECISION=5,
                               TRANSLATE_DRILL_CYCLES=True, OUTPUT_DOUBLES=False)
            post.values["PREAMBLE"] = post.values["PREAMBLE"].strip() + " G94"
        if PROFILE == "generic":
            post.values.update(PREAMBLE="G17 G54 G40 G49 G80 G90 G91.1 G94",
                               PRE_TOOL_CHANGE="M5", POSTAMBLE="M5\nM2")
        [(name, text)] = post.export2()
        if code not in text.splitlines():
            raise ValueError("unit mismatch")
        yield code, text


if __name__ == "__main__":
    with (OUT / "job-report.txt").open("w") as report:
        try:
            for source in ("mm", "inch"):
                for revision in (1, 2):
                    build(source, revision, report)
            print("PASS", file=report)
        except Exception:
            traceback.print_exc(file=report)
            raise
