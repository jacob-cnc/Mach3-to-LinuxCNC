# Conversational milling | Proposed extension to D06

**Planning only.** Jacob and Codex are designing the system together. Claude will build and test after Jacob approves the handoff. This replaces the feature-first proposal in 55aa7ba. The standalone [FreeCAD recommendation](decision.md) remains available.

## Decisions and current checkpoint

Conversational has its own top-level tab alongside Edit. Plan for LinuxCNC canned cycles where usable and equivalent expanded output elsewhere. Agree on the backend before designing toolpaths. No engine, implementation sequence or library is approved yet.

**Stage 1 is open.** Review the lathe lessons below with Jacob. Capture what worked in routine use, what needed workarounds and what he would change. The later sections are discussion material.

## Lathe evidence and questions

Reviewed Industry CAM Engine at ff97050. These are observations from source, regression cases and commit history. No tests were run for this planning review.

| Evidence | Question for the mill |
| --- | --- |
| [Restore tests](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/tests/unit/test_conversational_program_restore.py) cover active block identity, stale output, optional fields and rejection of malformed jobs. | When reopening a job, what should return exactly as saved, and what should be refreshed from the machine? |
| [Program tab](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/gui/program_tab.py) saves and restores form state when switching blocks. [Unit tests](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/tests/unit/test_segment_list_unit_conversion.py) distinguish display changes from geometry edits. | Which values should follow an operation when it is copied, and which should remain shared? |
| [Cleanup approach correction](https://github.com/jacob-cnc/Industry-CAM-Engine/commit/f3bc794) documents a clearance failure between passes. [Material sweep tests](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/tests/unit/test_material_sweep.py) distinguish a cut, a rub and a rapid through stock. | What did the operator need to see before trusting a transition between operations? |
| [Arc correction](https://github.com/jacob-cnc/Industry-CAM-Engine/commit/86e38c9) documents geometry that changed meaning after output rounding. | How should the GUI distinguish design intent, posted output and controller interpretation? |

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
