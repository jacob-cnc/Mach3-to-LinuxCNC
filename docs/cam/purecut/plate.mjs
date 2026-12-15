// Synthetic P4.6 offline trial. Bundle from the pinned PureCutCNC root.
import fs from "node:fs";
import { newProject, defaultTool, rectProfile, defaultStock } from "./src/types/project";
import { projectWithFeatures } from "./src/test/projectFixtures";
import { syncProjectSetups } from "./src/store/helpers/setups";
import { computeOperationToolpath } from "./src/engine/toolpaths/generateOperation";
import { normalizeToolForProject } from "./src/engine/toolpaths/geometry";
import { runPostProcessor } from "./src/engine/gcode/postprocessor";
import { BUNDLED_DEFINITIONS } from "./src/engine/gcode/definitions";
import { importDxfString } from "./src/import/dxf";
import { convertProjectUnits } from "./src/utils/units";
import { decodeProjectFormat } from "./src/store/helpers/projectFormat";
import { resolve } from "node:path";
const [input, output, trial = "controlled"] = process.argv.slice(2);
if (!input || !output || !["controlled", "boundary"].includes(trial)) throw Error("Expected input, output, [controlled|boundary]");
const stepdown = trial === "controlled" ? 3.2 : 3.175;
const bundled = BUNDLED_DEFINITIONS.find((d) => d.id === "linuxcnc");
const records = [];
for (const sourceUnits of ["mm", "inch"]) for (const revision of [1, 2]) {
  const begin = performance.now();
  const base = newProject("Plate", "mm");
  base.stock = defaultStock(88.9, 63.5, 12.7, "mm");
  base.stock.profile = rectProfile(-44.45, -31.75, 88.9, 63.5);
  base.origin = { name: "Origin", x: 0, y: 0, z: 12.7, visible: true };
  base.tools = [
    { ...defaultTool("mm", 1), name: "T1 end mill", diameter: 3.175 },
    { ...defaultTool("mm", 2), name: "T2 drill", diameter: 6.35, type: "drill" }
  ];
  const fileName = "plate-" + sourceUnits + ".dxf";
  const parsed = importDxfString(fs.readFileSync(resolve(input, fileName), "utf8"), { fileName, sourceUnits, targetUnits: "mm" });
  const shapes = parsed.shapes;
  if (parsed.warnings.length || shapes.length !== 6 || shapes.some((s) => !s.profile.closed)) throw Error("Unexpected import");
  const features = shapes.map(({ profile, layerName }, i) => ({
    id: "f" + i,
    name: layerName + i,
    kind: layerName === "DRILL" ? "circle" : "composite",
    folderId: null,
    sketch: { profile, origin: { x: 0, y: 0 }, orientationAngle: 0, dimensions: [], constraints: [] },
    operation: layerName === "PROFILE" ? "add" : "subtract",
    z_top: 12.7,
    z_bottom: 12.7 - (layerName === "DRILL" ? 6.35 : layerName === "POCKET" && revision === 2 ? 3.81 : 3.175),
    visible: true,
    locked: false
  }));
  const operations = ["pocket", "drilling", "edge_route_outside"].map((kind, i) => ({
    id: "op" + i,
    name: kind,
    kind,
    pass: "rough",
    enabled: true,
    showToolpath: true,
    debugToolpath: false,
    target: { source: "features", featureIds: features.filter((f) => f.name.startsWith(["POCKET", "DRILL", "PROFILE"][i])).map((f) => f.id) },
    toolRef: i === 1 ? "t2" : "t1",
    entryStrategy: "plunge",
    stepdown,
    stepover: 0.4,
    feed: 254,
    plungeFeed: 100,
    rpm: 1e3,
    pocketPattern: "offset",
    pocketAngle: 0,
    stockToLeaveRadial: 0,
    stockToLeaveAxial: 0,
    finishWalls: true,
    finishFloor: true,
    carveDepth: 1,
    maxCarveDepth: 1,
    drillType: "simple",
    retractHeight: 3
  }));
  const original = syncProjectSetups({ ...projectWithFeatures(base, features), operations });
  const stem = "plate-" + sourceUnits + "-v" + revision;
  const path = resolve(output, stem + ".json");
  fs.writeFileSync(path, JSON.stringify(original, null, 2));
  const reopened = decodeProjectFormat(JSON.parse(fs.readFileSync(path, "utf8"))).project;
  for (const units of ["mm", "inch"]) {
    const project = convertProjectUnits(reopened, units);
    const items = project.operations.map((operation) => {
      const tool = normalizeToolForProject(project.tools.find((t) => t.id === operation.toolRef), project);
      const toolpath = computeOperationToolpath(project, operation).result;
      if (!toolpath.moves.length || toolpath.warnings.length) throw Error(operation.kind + JSON.stringify(toolpath.warnings));
      return { operation, tool, toolpath };
    });
    if (items.length !== 3) throw Error("missing operation");
    for (const mode of ["stock", "expanded"]) {
      const definition = structuredClone(bundled);
      if (mode === "expanded") {
        definition.cannedCycles = null;
        definition.numberFormat.decimalPlaces = { inch: 6, mm: 6 };
        definition.motion.modalMotion = false;
      }
      const result = runPostProcessor({ project, definition, operations: items, options: { emitToolChanges: true, emitCoolant: false, programName: "plate" } });
      const file = stem + "-" + (units === "inch" ? "G20" : "G21") + "-" + mode + ".txt";
      fs.writeFileSync(resolve(output, file), result.gcode);
      records.push({ file, warnings: result.warnings, operations: items.map(({ operation, toolpath }) => ({ kind: operation.kind, count: toolpath.moves.length, bounds: toolpath.bounds })) });
    }
  }
  console.log(stem, Math.round(performance.now() - begin));
}
fs.writeFileSync(resolve(output, "report.json"), JSON.stringify(records, null, 2));
