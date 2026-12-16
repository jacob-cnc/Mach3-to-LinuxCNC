// Offline diagnostic only. Bundle in the same pinned source checkout as stages.mjs.
import fs from "node:fs";
import {resolve} from "node:path";
import {computeOperationToolpath} from "./src/engine/toolpaths/generateOperation";
import {convertProjectUnits} from "./src/utils/units";
import {decodeProjectFormat} from "./src/store/helpers/projectFormat";

const [root, units, variant = "default"] = process.argv.slice(2);
if (!["default", "straight"].includes(variant)) throw Error("unexpected link trial");
if (!["mm", "inch"].includes(units)) throw Error("expected mm or inch");
const factor = units === "mm" ? 1 : 25.4;
function points(path) {
  if (!path?.moves.length || path.warnings.length) throw Error("missing or warned path");
  return path.moves.map(m => [m.kind, ...[m.from, m.to].flatMap(p =>
    [p.x, p.y, p.z].map(v => {
      if (!Number.isFinite(v)) throw Error("invalid coordinate");
      return v * factor;
    }))]);
}
const rows = [];
for (const revision of [1, 2]) {
  const raw = fs.readFileSync(resolve(root, "plate-mm-v" + revision + ".json"), "utf8");
  const project = convertProjectUnits(decodeProjectFormat(JSON.parse(raw)).project, units);
  for (const op of project.operations) {
    if (op.kind === "pocket" && variant === "straight") {
      if (op.roundLinkCorners !== true) throw Error("expected rounded link baseline");
      op.roundLinkCorners = false;
    }
    const traced = computeOperationToolpath(project, op, {trace:true});
    const result = points(traced.result);
    const normal = points(computeOperationToolpath(project, op).result);
    if (JSON.stringify(result) !== JSON.stringify(normal)) throw Error("trace changed result");
    rows.push({revision, kind:op.kind, raw:points(traced.raw), result});
  }
}
console.log(JSON.stringify(rows));
