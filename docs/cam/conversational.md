# Conversational milling | Proposed extension to D06

**Planning only.** Jacob and Codex are designing the system together. Claude will build and test after Jacob approves the handoff. This replaces the feature-first proposal in 55aa7ba. The standalone [FreeCAD recommendation](decision.md) remains available.

## Decisions and current checkpoint

Conversational has its own top-level tab alongside Edit. Plan for LinuxCNC canned cycles where usable and equivalent expanded output elsewhere. Agree on the backend before designing toolpaths. No engine, implementation sequence or library is approved yet.

**Current checkpoint.** Jacob chose C for scenario A. Start from an operation form, with shared geometry available for picking and basic drawing. The engineering retrospective is below. The storage format, import policy and details of combined XY/Z moves are proposals for discussion. No implementation handoff yet.

## Operator requirements

- A valid tool-table entry suffices for tool selection. No mandatory assembly, shank, flute count, sketch, stock or finished model. Ask only for values needed by the selected calculation. Missing optional geometry limits the checks reported.
- Generate and show the path without stock. Display "No stock defined. Material removal is not simulated." Require stock for material simulation only. Never invent a stock envelope or claim remaining material is known.
- All features use one shared job origin. Store independent locations. An edge pick can supply a coordinate once. Defer associative offsets, constraints and cross-feature resizing. Copy, duplicate, mirror, arrays and bolt circles are in scope. A pattern can own its parameters without linking to the part outline.
- Plan for multi-feature irregular DXFs, lean 2.5D drawing and text engraving. Leave surfacing to external CAM. Defer STEP face selection pending a separate GUI and dependency review. Keep STEP exchange open.
- Allow independent XY feed, Z feed, XY spindle RPM and Z spindle RPM per operation. Preserve all four through edits, imports and reopening. Proposed shortcut: start with common values and expose overrides. A ramp or helix needs an explicit policy. Do not infer plunge solely from a nonzero Z change.

## DXF workflow evidence

Reviewed [DXF-Tooling at c779a7f](https://github.com/jacob-cnc/DXF-Tooling/tree/c779a7f) for the ProtoTRAK DPM RMX. Its [cleanup routines](https://github.com/jacob-cnc/DXF-Tooling/blob/c779a7f/README.md) preserve layers and units, split lines at contacts and fit splines to arcs within tolerance. The [join tests](https://github.com/jacob-cnc/DXF-Tooling/blob/c779a7f/tests/test_join_seams.py) retain parent segments and seams. The [point table](https://github.com/jacob-cnc/DXF-Tooling/blob/c779a7f/tests/test_points.py) gives selectable geometry a numeric counterpart. Evaluate those routines separately from the desktop UI. Confirm reuse rights before copying source.

Proposed desk exercise: import a drawing once, confirm units and place its origin once. Hide dimensions, select an irregular perimeter, two interior loops and a set of hole centers for separate operations. Let a click follow an unambiguous chain and ask for a branch only at a fork. Highlight gaps, overlaps and unconverted curves in situ. Preserve original entities, report fit tolerance and retain unresolved items for review. Never silently close a gap or discard a failed curve. An unrelated defect should leave usable selections available. Allow selection by point table or canvas. Changing the perimeter must leave independent hole coordinates alone.

## Proposed project format for review

Use a versioned JSON document with table-like collections and a published JSON Schema. Offer CSV templates for repeated rows such as hole centers. Keep a single authoritative value for each dimension. The grid and canvas edit the same data. No database service required.

| Record | Contents |
| --- | --- |
| Job | Schema version, explicit units, shared origin and axes, optional stock |
| Feature | Stable ID, kind and local parameters located in the job frame, or ordered line and arc loops. Preserve text and font identity for engraving. |
| Operation | Ordered ID, selected feature IDs, depths, tool number and cutting values with explicit units |
| Import details | Optional source IDs, layers, transform and approximation tolerance for traceability. Apply the transform once. |
| Generated revision | Frozen inputs, tool snapshot and output identity kept separately from the editable draft |

Example CSV columns for a metric center list are `id,x_mm,y_mm`. A column mapping or import setting supplies units for plain X,Y data. Keep the original pattern definition when expanding a bolt circle for display. Exporting its centers to CSV intentionally loses pattern editing. Whole-job JSON retains it. A form-defined rectangle owns its dimensions. Its derived edges are never a second editable copy.

Proposed equivalence check: type four centers, select four DXF circles, import four CSV rows, or submit a structured AI draft. With identical units, origin, order, operation settings and tool snapshot, compare the resolved centers and operation inputs. Preserve explicit ordering. Different source IDs and editing history may remain. Route every source through the same unit conversion, geometric validation and review. Report an invalid row or field by name. AI can propose a complete editable job through the same schema. Never treat an import as permission to load or start a program.

## Lathe engineering retrospective

Source review of Industry CAM Engine at ff97050. Priorities reflect recurring defects, consequence and breadth of change. The history does not establish engineering hours. No lathe tests or hardware were run.

### What cost the most rework

1. **Geometry had several owners.** The [arc investigation](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/docs/handoffs/2026-11-10-arc-segment-strategy.md) found at least four centre-selection implementations and three direction tests. A long sweep could become a short sweep. A wrong part outline could hide the same error in the gouge check. The [preview correction](https://github.com/jacob-cnc/Industry-CAM-Engine/commit/63dea5f) removed another independent construction. Give geometry one authoritative meaning, including plane, orientation, units and tolerance. Render from it. Test against independently specified reference shapes.
2. **The writer was still planning.** [Compensation extraction](https://github.com/jacob-cnc/Industry-CAM-Engine/commit/bc01228) moved decisions on entry, exit and corner treatment upstream. [Output rounding](https://github.com/jacob-cnc/Industry-CAM-Engine/commit/86e38c9) exposed another gap when a tiny arc became a complete circle after formatting. Validate both the intended operation and the controller's interpretation of the exact exported revision. A post must report unrepresentable geometry, never silently invent a substitute.
3. **The gap between operations was under-modelled.** A [cleanup approach](https://github.com/jacob-cnc/Industry-CAM-Engine/commit/f3bc794) crossed material left after the last roughing pass. A locally valid operation did not establish a valid transition. Require explicit incoming and outgoing state, including remaining material, active tool assembly and coordinate frame. Invalidate dependent results after upstream changes.
4. **Feature ownership preceded the data model.** A [DXF design review](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/docs/handoffs/2026-06-11-csv-import-export-and-dxf-architecture.md) deferred import because the editor could represent only part of a multi-feature drawing at once. Establish how one source model supports multiple selections and operations before selecting file translators.
5. **Requested and confirmed state diverged.** [Run From](https://github.com/jacob-cnc/Industry-CAM-Engine/commit/1254c9b) could act on the original program after requesting a different file. [Restore cases](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/tests/unit/test_conversational_program_restore.py) cover stale output and partial job state. Keep editable source, generated revision and controller-confirmed revision independently identifiable.

### What enabled later features

- **A small geometry interface.** The [architecture record](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/validation/architecture_baseline.json) documents centralizing kernel access and reducing dependency violations from 62 to 2. Its [regression rule](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/tests/architecture/test_architecture_ratchet.py) prevented new violations. The counts describe static rule findings, not machine errors. Evaluate the interface pattern independently of the OCP/build123d library choice.
- **One interpreter feeding several views.** [Cycle timing](https://github.com/jacob-cnc/Industry-CAM-Engine/commit/cd8bd7f) exposed a [G76 incompatibility](https://github.com/jacob-cnc/Industry-CAM-Engine/commit/2eaaf5e). [Simulation](https://github.com/jacob-cnc/Industry-CAM-Engine/commit/2dfa011) tied interpreted movement to source lines, tool and offsets. Reuse this principle for future native cycles. Keep an operation-to-source map even when one source line expands into many motions.
- **Tool geometry as data.** [Tool graphics](https://github.com/jacob-cnc/Industry-CAM-Engine/commit/b5ab130) enabled [swept material and interference checks](https://github.com/jacob-cnc/Industry-CAM-Engine/commit/c5d1ce6). Preserve cutting versus non-cutting geometry. The lathe's 2D insert sweep and thresholds do not establish mill behaviour.
- **Real parts as regression cases.** [Saved-job comparison](https://github.com/jacob-cnc/Industry-CAM-Engine/commit/4ca8277) separated textual differences from changed motion and changed material. Retain troublesome parts, expected dimensions and explicit failures. Two generations of the same faulty algorithm can agree, so include independent expected results.

## Bracket exercise and decision

Use independent coordinates. The linked case below illustrates the deferred alternative.

Imagine an existing bracket located from a known corner. The operator needs one rectangular pocket from a dimensioned print. The outside contour is unknown. Enter the pocket location, size, corner radius and depth. Start at X10 with a 30 mm width. Place two hole centers at X45 alongside the straight section of the right wall, 5 mm outside it. Then widen the pocket to 35 mm.

| Anchor during edit | New wall X | Fixed hole X | Hole X if linked to wall + 5 mm |
| --- | ---: | ---: | ---: |
| Left wall | 45 | 45 | 50 |
| Center | 42.5 | 45 | 47.5 |

Try two prints with identical starting geometry. One dimensions the holes from the bracket datum, the other from the pocket wall. The same initial coordinates express different design intent. On the first print, flag the new overlap for review without silently moving the holes. On the second, check whether the operator can predict the new positions before accepting the edit.

For the initial release, the operator explicitly revises the second print's hole locations. A geometric conflict can be highlighted without introducing a constraint solver.

### Proposed handling of missing information

Separate saving a draft, calculating a result, checking it and authorizing execution. For each missing value identify the specific result or check affected.

| Situation | Proposed response |
| --- | --- |
| Feed supplied directly, flute count unknown | Leave chip load unavailable. Ask for flute count if calculating feed from chip load. |
| Shank, holder or fixture geometry missing | Identify exactly which collision checks are unavailable. Keep partial coverage visible on review. |
| Required dimension missing or geometry impossible | Preserve the draft and explain which calculation cannot proceed. An acknowledgement cannot supply a value. |
| Known interference | Show the conflicting objects separately from incomplete checks. Leave override eligibility unresolved. |

Open questions include whether incomplete coverage needs acknowledgement, what changes invalidate it, and which conflicts require correction. No override or execution policy is approved.

## Operator experience example for discussion

Imagine a four-hole mounting plate. Open Conversational, choose a rectangular pattern, enter its centre, pitch and row/column counts, then pick a drill from Tools. Show four numbered centres, the origin, dimensions and travel order immediately. Allow a one-hole pattern without an artificial pitch. Add a pocket, duplicate it, or suppress a step without editing text. Changing pitch should flag dependent operations for review.

| Left | Centre | Right |
| --- | --- | --- |
| Ordered operations with tool, name, enable, duplicate, move and remove | Dimensioned sketch of the selected feature, switch to whole-job toolpath | Setup or selected operation fields, units, tool snapshot and validation |
| New / Open / Save job | Highlight corresponding posted lines and flagged approaches | Generate revision / Compare / Open in Edit |

On narrow screens switch between parameters and sketch. Show draft, generated revision and controller-loaded revision separately. A saved job may be incomplete. Only a valid job may produce a program. Preserve unsaved form edits on navigation.

## Options researched

| Candidate | Useful capability | Decision for this mill |
| --- | --- | --- |
| [PB_Conversational](https://github.com/DominicZe-DZ/PB_Conversational) | MIT project with separate Python generators and sketches for pockets, contours and thread milling. [Pocket source](https://github.com/DominicZe-DZ/PB_Conversational/blob/main/pb_conversational/pocket_gen.py) supports both units and imports helpers from other modules. | Best code reuse candidate. Evaluate isolated geometry routines with a pinned revision and retained license. Its centred-pocket assumptions, helical options, optional coolant and machine-coordinate retract require review. Do not install its Probe Basic UI or configuration editor. |
| [LinuxCNC QtVCP NGCGUI](https://linuxcnc.org/docs/html/gui/qtvcp-widgets.html) | Parameter forms and assembling multiple features from subroutines. | Useful workflow reference. Output retaining O-calls, parameters or external files fails our normal program rules. Evaluate only self-contained literal output. |
| [NativeCAM](https://github.com/FernV/NativeCAM) | Mill feature catalog and LinuxCNC integration for AXIS and Gmoccapy. | Standalone comparison only. Screen integration and subroutine path requirements make it a poor fit for our existing Windows mock and PyQt5 application. |
| [LinuxCNC simple generators](https://github.com/LinuxCNC/simple-gcode-generators) | Facing, patterns and CP1 conversational examples. | Reference cases. Review each license and runtime before reuse. The [legacy pocket example](https://github.com/LinuxCNC/simple-gcode-generators/blob/master/pocket/pocket.py) uses old Tkinter conventions. |
| [Tormach PathPilot](https://knowledgebase.tormach.com/1100mx/pathpilot-tools-and-features-1100mx) | Shop-floor forms, patterns, pockets and editable steps. | Interaction benchmark only. Build our own presentation. |

## Proposed integration boundaries

- Reuse the [Industry CAM project-to-editor workflow](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050f57cd532e6461fd790b5679ba55b200d2/gui/edit_tab.py). Do not import turning operations, the lathe post or diameter conventions. Keep the generator independent of Qt, LinuxCNC, HAL and machine commands.
- Add a versioned mill-only JSON job with stable operation IDs, optional stock and shared work origin, explicit G54, tool number and diameter snapshot, typed operation parameters, output units and post version. Store linear quantities in canonical inches. The visible IN/MM toggle only changes rendering. Changing post units is explicit. Tools are read-only here. Flag missing or changed tool data before regeneration. Never write offsets or tooling from CAM.
- The [current program subset](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/5f9f852/machine/program_subset.py) excludes canned cycles. Treat that as an integration gap. Later, assess each cycle against the target interpreter, preview, validation, simulation and restart behavior. Preserve the operation intent across native and expanded output. If neither representation can preserve intent, explain why and decline generation. Keep both pumps manual.
- Validate dimensions, cutter fit, entry capability, depth ordering, clearance and finite numeric input. Require explicit setup and cutting data. Distinguish geometry bounds from machine and fixture clearance. Show initial position assumptions. Drawing is optional. Build the final preview from actual posted bytes.
- Save a new program revision and manifest with source and output SHA-256, tool snapshot, generator version and line map. Compare against the previous revision. Manual G-code edits create a separate branch of the job. Preserve those edits and offer a diff on regeneration. No reverse parsing or silent overwrites.
- Expose the existing dirty-buffer confirmation in [EditTab._request_open](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/5f9f852/gui/edit/edit_tab.py) through a shared public entry point. Avoid direct set_text or open_file calls that bypass confirmation. Invalidate stale checks and label the old loaded file explicitly. Draft edits never replace the controller program. Preserve [the normal review sequence](../program-handoff.md) and independent explicit Load and Start actions.

## Planning sequence for discussion

1. Gather Jacob's lathe experience and agree which patterns to keep, adapt or retire.
2. Evaluate open-source components by capability, license, maintainability, dependencies and portability. Reuse decisions remain open.
3. Agree on job ownership, persistence, geometry, units, coordinate frames, stock and workholding. Define material removal and remaining stock, revisions and dependencies, DXF and STEP/STP import and export, tool data and error handling. Record unresolved alternatives and agree on the backend together.
4. Only after backend agreement, discuss operation semantics, toolpaths, native cycles and expanded equivalents. Define how preview, Edit and controller checks stay consistent.
5. Agree on tab interaction and the Claude handoff, including staged delivery, acceptance criteria and exclusions. Obtain Jacob's approval before implementation.
