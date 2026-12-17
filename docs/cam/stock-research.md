# Milling stock research | 2026-12-16

Planning only. [Conversational decisions](conversational.md) cover optional stock, independent placements and sequence approval. This review compares source and documentation. No runtime benchmarks or licensing clearance are implied.

## What transfers from Industry CAM Engine

Reviewed revision ff97050. Two generations matter.

- The [May simulation note](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/.kiro/specs/material-removal-simulation/SHELVED.md) records inaccurate playback and disables that approach. A plausible animation alone cannot establish remaining stock.
- The later [material sweep](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/validation/material_sweep.py) keeps before/after material and indexed contact reports. It checks contact against the material present before subtraction. Missing shapes leave the state unchanged and the corresponding check unavailable. Reuse those semantics. Propagate uncertainty downstream when a cut cannot be modeled.
- The [viewer worker](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/gui/components/sim_viewer.py#L339) moves computation off the UI thread. Adapt that pattern with cancellation and revision checks. A stale worker must never overwrite a newer job.
- Adapt the [regression cases](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/tests/unit/test_material_sweep.py) for expected surfaces, missing shapes and non-cutting contact. Leave the radius/Z insert hull, turn-specific thresholds and revolved stock behind. Saving a complete mill grid after every move would be expensive.

## Candidate implementations

| Candidate and source | Practical reuse | Limitation |
| --- | --- | --- |
| [FreeCAD CPU simulator](https://github.com/FreeCAD/FreeCAD/blob/main/src/Mod/CAM/PathSimulator/App/VolSim.h), LGPL-2.1-or-later | Study its XY float array, local updates and mesh extraction. A NumPy version could use the [existing mill dependency](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/fc8bdaf/runtime/requirements-mill.txt). | [Direct integration](https://github.com/FreeCAD/FreeCAD/blob/main/src/Mod/CAM/PathSimulator/App/PathSim.h) brings FreeCAD and OpenCascade shape types. One height per cell loses overhangs and internal voids. |
| [Shapely](https://shapely.readthedocs.io/en/stable/) BSD-3-Clause with [GEOS](https://libgeos.org/) LGPL | Represent constant-depth regions as polygons at distinct Z levels. Useful for section queries, pocket islands and independent checks of simple cases. | Planar operations need explicit Z bookkeeping. [Circular buffers](https://shapely.readthedocs.io/en/stable/reference/shapely.buffer.html) approximate curves. Sloping cuts and many distinct depths increase work. |
| [CAMotics](https://github.com/CauldronDevelopmentLLC/CAMotics), [GPL-2.0-or-later](https://github.com/CauldronDevelopmentLLC/CAMotics/blob/master/LICENSE) | External comparison for common three-axis programs. | Check interpreter and tool conventions first. No assumption of LinuxCNC equivalence or a ready per-operation query API. |
| [TRMachinist](https://github.com/TRMachinist/TRMachinist), Apache-2.0 | [Triple-dexel subtraction](https://github.com/TRMachinist/TRMachinist/blob/main/src/TRMachinist.Core/TripleDexelProfileRows.cs) tracks material along rows from three directions. Explore for shapes a top-only grid cannot express. | Experimental .NET 8 core adds another runtime. Evaluate as a separate worker if needed. |
| [Manifold](https://github.com/elalish/manifold), Apache-2.0 | Python bindings and solid mesh Boolean operations for a future reference model or complex blanks. | Requires valid meshes and swept tool solids. Benchmark repeated differences and mesh growth before interactive use. |

Check source rights and packaged dependencies before importing code. No top-level license was identified in the reviewed Industry CAM Engine tree.

## Proposed boundary

1. **Playback.** Accept an initial blank, placement, tool shape and ordered interpreted moves with operation and source IDs. Display stock derived from those moves. Never subtract the requested feature outline as proof that the tool reached it. No stock means path preview only.
2. **Queries.** Provide a snapshot before or after an operation, material in a region, a section at Z and remaining material relative to a supplied target. Return coverage, resolution, units and uncertainty. Distinguish unknown from empty. A desired pocket region suffices for a local comparison. No finished solid required.
3. **Optional planning.** A later operation may read a qualified snapshot of its predecessors. Require a known target and adequate coverage for the requested decision. Never let a coarse display grid alone justify skipping a cut or declaring clearance. Keep ordinary programming available when a stock-dependent calculation is unavailable.

Keep the project independent of arrays, polygons or meshes. Record blank definition, placement, input revision, tool geometry, sequence, engine version and tolerance with derived results. Cache changed tiles or replay from periodic checkpoints. Give each blank independent state even if initial storage is shared. Invalidate affected successors on edits or approved reorder. Reconcile planning estimates with the final interpreted output before presenting them as verified. Cross-blank transitions belong to the execution review.

### Tool metadata boundary

Follow the [tool data proposal](conversational.md#tool-data-and-simulation). Mark stock derived from comment-based shapes as illustrative through subsequent snapshots. Exclude it from planning and clearance decisions, including after a cache reload. Changing the comment can refresh the illustration independently of the program.

## Lightweight comparison before choosing

For a hypothetical 300 x 400 mm rectangle, one float32 height per cell at 0.1 mm pitch uses 48 MB per blank. At 0.05 mm it uses 192 MB. Four dense copies at the finer pitch use 768 MB before history, masks or graphics. These are arithmetic estimates, not timings. Display resolution must never silently determine planning precision.

After implementation approval, compare tiled heights and polygon layers on a small common set. Use a rectangular recess with an island, a through hole, a narrow ridge between samples, a sloped entry and a missing cutter shape. Compare sections and volume against known simple solids where possible. Repeat across four offsets with a T1/T2/T1 reorder. Check playback seek, stale-result rejection, peak memory and interaction delay on the target PC. A missed ridge must produce bounded uncertainty or an unsupported result for planning. Avoid maintaining two production engines until evidence justifies it.

**Agreed evaluation direction.** Evaluate tiled heights first for playback and basic queries, with polygon sections as an independent reference for constant-depth cases. Keep the query API capable of multiple material intervals at one XY position so a richer backend can replace the initial representation. Snapshots here serve only the current job. Design of cross-job simulated stock reuse is deferred. See the [Save As workflow](conversational.md#second-operations).
