# Conversational milling | Backend and workspace decision

Source review, 2026-12-16. Planning only. [Agreed scope](conversational.md) remains in force. No external code copied, independent compilation attempted, hardware operated or release approval implied.

## Recommendation

**Agreed workspace.** [Conversational Mill](https://github.com/jacob-cnc/Conversational-Mill) is a standalone general-purpose application with the 3040 as its first supported machine. Launch or focus it from the top-level Conversational entry or open it directly for offline programming. Keep the controller GUI the sole machine client. Share data definitions and read-only machine snapshots.

Use a common job and geometry model with specialized planners. Keep ordered moves, warnings, source IDs and coverage information independent of the generator. One LinuxCNC post and review process handles all planners. A library's native post must not bypass agreed units, independent feed groups, work offsets, group locks, serialization or approval rules.

## Can FreeCAD adaptive run independently?

**Likely at the C++ source level. No verified standalone binary yet.** Inspected FreeCAD [31a6a23](https://github.com/FreeCAD/FreeCAD/tree/31a6a230d4fb5343c95da0d1ffb0a5bca44ff618/src/Mod/CAM).

1. [Adaptive.hpp](https://github.com/FreeCAD/FreeCAD/blob/31a6a23/src/Mod/CAM/libarea/Adaptive.hpp#L75-L131) and [Adaptive.cpp](https://github.com/FreeCAD/FreeCAD/blob/31a6a23/src/Mod/CAM/libarea/Adaptive.cpp#L1759-L1782) expose Adaptive2d::Execute. The direct includes are the local header, standard C++ and Clipper2. The cleared-area helper is implemented in the same translation unit. No direct FreeCAD application, Qt, Python or OpenCascade dependency was found in those two files. Plan on C++20 for std::numbers.
2. [FreeCAD's Clipper setup](https://github.com/FreeCAD/FreeCAD/blob/31a6a23/cMake/FreeCAD_Helpers/SetupClipper2.cmake) requires **Clipper2Z with USINGZ**. Match the [bundled 2.0.1 build](https://github.com/FreeCAD/FreeCAD/blob/31a6a23/src/3rdParty/Clipper2/CMakeLists.txt) first. The core uses Z fields as edge metadata. This does not make the planner a 3D cutting engine.
3. The [area-native target](https://github.com/FreeCAD/FreeCAD/blob/31a6a23/src/Mod/CAM/libarea/CMakeLists.txt) links FreeCAD Import. The [Python operation](https://github.com/FreeCAD/FreeCAD/blob/31a6a23/src/Mod/CAM/Path/Op/Adaptive.py) imports FreeCAD, Path, area and PySide. Even [adaptive_common.py](https://github.com/FreeCAD/FreeCAD/blob/31a6a23/src/Mod/CAM/Path/Base/Generator/adaptive_common.py) imports FreeCAD and Part. Extracting the two C++ files is a different proposition from installing the existing extension.
4. Inputs include stock, target and previously cleared planar paths plus a progress callback. Outputs include XY paths tagged by motion type, entry information, return type, cleared area and failure flags. Our adapter owns units, topology, depth scheduling, toolpath start selection, feeds, approaches, linking, output and validation. Respect start failures and incomplete clearing. An upstream link label cannot establish fixture clearance.
5. [The core clamps its tolerance parameter to 0.01–1.0](https://github.com/FreeCAD/FreeCAD/blob/31a6a23/src/Mod/CAM/libarea/Adaptive.cpp#L1769-L1778) and uses it in step scaling. This is neither a certified contour error nor the project's 0.002 mm DXF conversion limit. Keep source curves intact. Account separately for tessellation, planning error and output rounding. Evaluate adaptive roughing with independent finishing first.
6. A planar cleared-path input is useful for rest machining. It cannot establish which depths are clear, tool reach or the validity of a previous stock estimate. Use [qualified per-blank stock](stock-research.md) or an explicitly defined prior operation. Keep ordinary pocketing available without stock. A bounded planning region must never be labeled measured stock.

### Small feasibility check after approval

Compile the pinned pair and matching Clipper2Z outside the FreeCAD tree on Debian first. Inspect linked libraries on a machine without FreeCAD. Exercise a pocket with an island, a partially cleared region, an impossible entry and cancellation. Check geometry against independent boundaries, flag handling and retained islands. Compare with FreeCAD's [adaptive tests](https://github.com/FreeCAD/FreeCAD/blob/31a6a23/src/Mod/CAM/CAMTests/TestPathAdaptive.py). Confirm memory and response on the mill PC and packaging on Windows before promising portability. A failure defers adaptive only. Keep ordinary pockets and thread milling available. No such build has been run.

## Capability matrix

Direct means a library primitive behind our adapter. Adapt means reuse selected source after review. Reference means study behavior only. Build means project-owned logic. Each row includes the missing mill work. None asserts production readiness.

| Operation | Best candidate and reuse level | Mill-specific work |
| --- | --- | --- |
| Rectangular, round and boundary facing | Direct Clipper2 intersections. Reference [FreeCAD facing](https://github.com/FreeCAD/FreeCAD/blob/31a6a23/src/Mod/CAM/Path/Base/Generator/directional_facing.py) | Coverage, boundary extensions, ordering and links |
| Rectangular and circular pockets | Adapt [PB pocket](https://github.com/DominicZe-DZ/PB_Conversational/blob/f63014f/pb_conversational/pocket_gen.py) | Map centered shapes to job placement, independent starts, finish passes and allowances |
| Irregular pockets and islands | Direct Clipper2 offsets and Booleans. Shapely for independent checks | Loop hierarchy, split regions, unreachable corners and coverage |
| Inside, outside and open profiles | Adapt [PB contour](https://github.com/DominicZe-DZ/PB_Conversational/blob/f63014f/pb_conversational/contour_gen.py) for supported outside shapes. Direct offsets elsewhere | Open-side semantics, preserve arcs, joins, selected start and direction |
| Straight, angled and curved slots | Reference [NativeCAM slot forms](https://github.com/FernV/NativeCAM/tree/2ba64e6/cfg/mill) and [FreeCAD Slot](https://github.com/FreeCAD/FreeCAD/blob/31a6a23/src/Mod/CAM/Path/Op/Slot.py) | Shared centerline and width model including exact-fit cutters |
| Spot, standard, peck and chip-breaking drilling | Reference [LinuxCNC cycles](https://linuxcnc.org/docs/stable/html/gcode/g-code.html), NativeCAM arrays and PB drill calculations | Assess G81/G82/G83/G73 individually. Resolve retract, peck and modal behavior, expand where intent differs. Verify interpreter, restart and current subset checks |
| Circular and helical hole interpolation | Adapt PB circular geometry. Reference [FreeCAD helix](https://github.com/FreeCAD/FreeCAD/blob/31a6a23/src/Mod/CAM/Path/Base/Generator/helix.py) | Depth endpoints, move purpose, separate entry feeds and final-pass semantics |
| **Thread milling, required** | Adapt [PB thread planner](https://github.com/DominicZe-DZ/PB_Conversational/blob/f63014f/pb_conversational/thread_mill_gen.py). Compare [FreeCAD ThreadMilling](https://github.com/FreeCAD/FreeCAD/blob/31a6a23/src/Mod/CAM/Path/Op/ThreadMilling.py) | PB separates validation, planning and posting. Review 60-degree ISO/UN, spindle direction, tool-tip and tooth-offset assumptions. Confirm supported cutters and thread families before committing. No FreeCAD dependency required for this candidate |
| Internal, external and selected-edge chamfer | Adapt PB hole chamfer where applicable. Reference [FreeCAD Deburr](https://github.com/FreeCAD/FreeCAD/blob/31a6a23/src/Mod/CAM/Path/Op/Deburr.py) | Edge side and explicit operation dimensions. Never derive motion from comment tags |
| DXF, text, circular lettering and serialization | Adapt [DXF-Tooling](dxf-reuse.md). Reference [FreeCAD engraving](https://github.com/FreeCAD/FreeCAD/blob/31a6a23/src/Mod/CAM/Path/Op/Engrave.py) | Font licensing and layout, stroke and outline geometry, portable curves and placement-specific strings |
| Connected line and arc events | Adapt DXF geometry. Reference NativeCAM polyline forms | Incremental editing, orientation, joins and shared arc representation |
| Position, pause and custom blocks | Build on the mill's [program checks](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/1633f1f/machine/program_check.py) | Track state changes, identify unmodeled effects and preserve review boundaries |
| Rest machining, high priority | Direct polygon differences, adapt Industry CAM history concepts, evaluate adaptive cleared-path input | Compute residuals per depth and placement, distinguish unknown coverage, reject stale estimates for planning |
| Adaptive clearing, high priority | Adapt FreeCAD C++ pair above | Standalone build, error budgets, packaging and job adapter |
| Trochoidal slots, later | Build dedicated strategy on slot geometry | Adaptive clearing alone does not establish trochoidal slot support |
| In-program probing, later | Reference existing mill probing models | Separate controller review and verification. No live enablement |
| Tapping, dedicated hole finishing and surfacing | Outside release. [OpenCAMLib](https://github.com/aewallin/opencamlib/tree/1a450b7) offers cutter contact and waterline algorithms | No tapping on current hardware. Retain drill/pocket alternatives. Leave 3D surfacing external |

## Dependencies and reuse boundaries

- [PB_Conversational](https://github.com/DominicZe-DZ/PB_Conversational/tree/f63014f) is MIT. Retain notices. Thread planning is the strongest first candidate. Pocket and contour import sibling helpers and effort logic. Avoid adopting their complete G-code writers.
- [Clipper2](https://github.com/AngusJohnson/Clipper2/tree/4be4655) is Boost-1.0. Prefer one pinned clipping implementation for production offsets. Keep analytic arcs upstream of polygon conversion. [Shapely](https://shapely.readthedocs.io/en/stable/) is BSD-3-Clause over [GEOS](https://libgeos.org/) LGPL. Start with it as an independent planar comparison and evaluate existing reuse before shipping two geometry stacks.
- Adaptive files are LGPL-2.1-or-later. [OpenCAMLib](https://github.com/aewallin/opencamlib/blob/1a450b7/COPYING) is LGPL-2.1 and lower priority. Adaptive sampling of a surface differs from adaptive pocket clearing. [NativeCAM](https://github.com/FernV/NativeCAM/tree/2ba64e6) is GPL-2.0 with GTK integration. Use its catalog for comparison. Review exact source, notices, modification and distribution obligations before shipping any borrowed code. Process separation alone does not resolve licensing.
- Industry CAM Engine [kernel boundary](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/geometry/kernel.py), [move model](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/models/moves.py), [material history](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/validation/material_sweep.py) and [editor](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/gui/edit_tab.py) are design references. Confirm internal reuse rights. Exclude lathe coordinates, turning post and revolved stock.

## Workspace choice

| Option | Operator experience | Main tradeoff |
| --- | --- | --- |
| Existing tab | Familiar navigation and directly shared state | Least display area. CAM and machine GUI share a process |
| Separate window in the machine process | Full screen, shared Qt state, easy return | A native library crash can still close both windows. Offline launch needs a shell |
| Separate CAM process, integrated launcher | Full workspace, offline use and a separate failure boundary | Requires a local connection, stale-data handling and compatible versions |

Recommend the third option with one installation and a shared theme. Launch or focus the existing workspace, remember its position, provide **Return to Mill** and keep the machine UI reachable on one screen. Do not embed a foreign process window. Evaluate focus, keyboard shortcuts and resource contention on the target PC. Isolation cannot guarantee responsiveness under load.

### Minimum integration contract

1. The mill GUI owns controller interaction. Publish a versioned read-only snapshot on connect and changes. Include machine profile, session, revision, units, tool numbers, native dimensions, optional comments, offset availability and work frames. The [live backend](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/1633f1f/machine/live_backend.py#L392-L416) obtains dimensions from controller status and merges comments from disk. Reuse its [snapshot data](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/1633f1f/machine/interface.py#L244). A shared Python package alone cannot keep two processes synchronized.
2. Evaluate a user-local socket with a small versioned message set for snapshot, refresh, open for review and acknowledgement. No controller commands. For a Qt option see [local sockets](https://doc.qt.io/qt-6/qlocalsocket.html). Confirm availability in the target PyQt5 package. The shared core must also open JSON without Qt, HAL or LinuxCNC.
3. Start CAM with current GUI units when connected. Show CAM units locally and capture the displayed units at Generate. Offline edits remain available. Mark stored dimensions stale or missing after disconnect. Reconcile on reconnect or profile change. Never silently replace a job tool or update the controller table. If T5 changes from 6 to 10 mm during programming, flag dependent results before handoff.
4. Only full Generate creates NGC. Send to Edit offers path, byte digest, job revision and setup identity. Recheck bytes and input freshness. Use the [unsaved edit guard](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/1633f1f/gui/edit/edit_tab.py#L459). Acknowledge only the actual accepted revision. On cancel, stale data, unavailable GUI or incompatible version leave the previous program untouched. Keep manual file opening available. No automatic loading, starting or replaying old requests.
5. Respect [ProgramGate](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/1633f1f/gui/program_gate.py) and its immutable loaded identity. A CAM preview or standalone simulation cannot confer a controller pass. Restarting CAM must leave the loaded program alone. A crash or canceled computation must leave the last good project and output intact.

## Integration risk and suggested order after approval

The [SIM subset](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/1633f1f/machine/program_subset.py#L1-L24) currently accepts G54 only and [explicitly rejects helical arcs](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/1633f1f/machine/program_subset.py#L297), multi-turn arcs and cycles. These are mill review restrictions, not a claim about LinuxCNC interpreter capabilities. Expanded drilling alone cannot solve thread milling or offset changes.

1. Confirm the workspace decision and shared data contract. Prove the handoff with an existing reviewed sample, a changed tool and a dirty Edit buffer before building the catalog.
2. Prioritize a SIM review plan for thread helices, including preview and restart behavior, then repeated placements and native cycles. Require agreement across interpreter, subset policy, posted preview and restart evaluation. Keep unsupported cases explicit. Leave live operation outside this work.
3. Evaluate PB planning and the isolated adaptive build independently. Gate each on representative accepted and rejected cases. Defer adaptive or rest machining independently if needed. Neither may delay required thread milling.
4. Before release, check reopening a saved job offline, reconnecting, canceling handoff, replacing an output after review, switching focus on one monitor and closing CAM while the GUI remains open. Scope this to offline and SIM.
