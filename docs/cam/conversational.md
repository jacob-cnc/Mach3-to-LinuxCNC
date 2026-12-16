# Conversational milling | Proposed extension to D06

**Planning only.** Jacob and Codex are designing the system together. Claude will build and test after Jacob approves the handoff. This replaces the feature-first proposal in 55aa7ba. The standalone [FreeCAD recommendation](decision.md) remains available.

## Decisions and current checkpoint

Conversational has its own top-level tab alongside Edit. Plan for LinuxCNC canned cycles where usable and equivalent expanded output elsewhere. Agree on the backend before designing toolpaths. No engine, implementation sequence or library is approved yet.

**Stage 1 is open.** Jacob wants an engineering retrospective. Recover the choices that caused repeated fixes or enabled new features. The lathe's revolved profile and operator workflow are outside the mill requirements. Later sections are discussion material.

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

### Decision to discuss

Should each physical part have a persistent geometric identity independent of the operations that reference it, while allowing simple jobs without a finished CAD model? This question precedes choosing stock, geometry, exchange formats or a toolpath backend.

## Bracket exercise for discussion

Jacob wants routine work to stay faster than equivalent CAM work while retaining useful collision checks. CAD scope and override policy remain open.

Imagine an existing bracket located from a known corner. The operator needs one rectangular pocket from a dimensioned print. The outside contour is unknown. Enter the pocket location, size, corner radius and depth. Start at X10 with a 30 mm width. Place two hole centers at X45 alongside the straight section of the right wall, 5 mm outside it. Then widen the pocket to 35 mm.

| Anchor during edit | New wall X | Fixed hole X | Hole X if linked to wall + 5 mm |
| --- | ---: | ---: | ---: |
| Left wall | 45 | 45 | 50 |
| Center | 42.5 | 45 | 47.5 |

Try two prints with identical starting geometry. One dimensions the holes from the bracket datum, the other from the pocket wall. The same initial coordinates express different design intent. On the first print, flag the new overlap for review without silently moving the holes. On the second, check whether the operator can predict the new positions before accepting the edit.

Open decision for Jacob: should picking an edge copy its coordinate once or create a persistent reference by default? Try both with a visible way to switch, and count extra clicks and unexpected changes.

Compare three paper workflows against the same job in familiar CAM software.

- Operation forms only. Can the operator keep the holes related to the wall without recalculating coordinates?
- Sketch first. How much drawing and constraint entry does the first pocket require?
- Form first with optional geometry editing. The form and drawing edit one definition. Offer a wall reference when placing holes. Show which features move before accepting an edit.

Repeat the width edit with the left wall fixed and with the center fixed. Does the operator know which edge will move? Count time to first usable draft, mandatory fields, interruptions and manual recalculations after the edit. Include setup time and compare equivalent verification coverage.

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

## Integration boundaries

- Reuse the [Industry CAM project-to-editor workflow](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050f57cd532e6461fd790b5679ba55b200d2/gui/edit_tab.py). Do not import turning operations, the lathe post or diameter conventions. Keep the generator independent of Qt, LinuxCNC, HAL and machine commands.
- Add a versioned mill-only JSON job with stable operation IDs, stock and work origin, explicit G54, tool number and diameter snapshot, typed operation parameters, output units and post version. Store linear quantities in canonical inches. The visible IN/MM toggle only changes rendering. Changing post units is explicit. Tools are read-only here. Flag missing or changed tool data before regeneration. Never write offsets or tooling from CAM.
- The [current program subset](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/5f9f852/machine/program_subset.py) excludes canned cycles. Treat that as an integration gap. Later, assess each cycle against the target interpreter, preview, validation, simulation and restart behavior. Preserve the operation intent across native and expanded output. If neither representation can preserve intent, explain why and decline generation. Keep both pumps manual.
- Validate dimensions, cutter fit, entry capability, depth ordering, clearance and finite numeric input. Require explicit setup and cutting data. Distinguish geometry bounds from machine and fixture clearance. Show initial position assumptions. The sketch is for authoring. Build the final preview from actual posted bytes.
- Save a new program revision and manifest with source and output SHA-256, tool snapshot, generator version and line map. Compare against the previous revision. Manual G-code edits create a separate branch of the job. Preserve those edits and offer a diff on regeneration. No reverse parsing or silent overwrites.
- Expose the existing dirty-buffer confirmation in [EditTab._request_open](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/5f9f852/gui/edit/edit_tab.py) through a shared public entry point. Avoid direct set_text or open_file calls that bypass confirmation. Invalidate stale checks and label the old loaded file explicitly. Draft edits never replace the controller program. Preserve [the normal review sequence](../program-handoff.md) and independent explicit Load and Start actions.

## Planning sequence for discussion

1. Gather Jacob's lathe experience and agree which patterns to keep, adapt or retire.
2. Evaluate open-source components by capability, license, maintainability, dependencies and portability. Reuse decisions remain open.
3. Agree on job ownership, persistence, geometry, units, coordinate frames, stock and workholding. Define material removal and remaining stock, revisions and dependencies, DXF and STEP/STP import and export, tool data and error handling. Record unresolved alternatives and agree on the backend together.
4. Only after backend agreement, discuss operation semantics, toolpaths, native cycles and expanded equivalents. Define how preview, Edit and controller checks stay consistent.
5. Agree on tab interaction and the Claude handoff, including staged delivery, acceptance criteria and exclusions. Obtain Jacob's approval before implementation.
