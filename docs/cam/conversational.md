# Conversational milling | Proposed extension to D06

**Recommendation for Jacob.** Add a Conversational workspace inside Edit for common 2.5D jobs at the mill. Keep [standalone FreeCAD](decision.md) for CAD geometry, complex profiles and 3D work. Start with an offline prototype. This is a source and documentation review, with no new engine installed or qualified.

## Operator experience

Imagine a four-hole mounting plate. Open Edit > Conversational, choose a rectangular pattern, enter its centre, pitch and row/column counts, then pick a drill from Tools. Show four numbered centres, the origin, dimensions and travel order immediately. Allow a one-hole pattern without an artificial pitch. Add a pocket, duplicate it, or suppress a step without editing text. Changing pitch should update only that operation and the moves connecting it.

| Left | Centre | Right |
| --- | --- | --- |
| Ordered operations with tool, name, enable, duplicate, move and remove | Dimensioned sketch of the selected feature, switch to whole-job toolpath | Setup or selected operation fields, units, tool snapshot and validation |
| New / Open / Save job | Highlight corresponding posted lines and flagged approaches | Generate revision / Compare / Open in Edit |

Keep the existing eight top-level tabs. On narrow screens switch between parameters and sketch. Show draft, generated revision and controller-loaded revision separately. A saved job may be incomplete. Only a valid job may produce a program. Preserve unsaved form edits on navigation.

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
- Build geometry once, then generate literal motion and a map from operation IDs to posted line ranges. Use the existing [program subset](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/5f9f852/machine/program_subset.py). Expand drilling to explicit moves. Exclude canned cycles, helices, subroutine calls, machine-coordinate retracts and probing. Keep both pumps manual. Reject unsupported features with the operation name and reason. Never remove unsupported commands from someone else's program to make it pass.
- Validate dimensions, cutter fit, entry capability, depth ordering, clearance and finite numeric input. Require explicit setup and cutting data. Distinguish geometry bounds from machine and fixture clearance. Show initial position assumptions. The sketch is for authoring. Build the final preview from actual posted bytes.
- Save a new program revision and manifest with source and output SHA-256, tool snapshot, generator version and line map. Compare against the previous revision. Manual G-code edits create a separate branch of the job. Preserve those edits and offer a diff on regeneration. No reverse parsing or silent overwrites.
- Expose the existing dirty-buffer confirmation in [EditTab._request_open](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/5f9f852/gui/edit/edit_tab.py) through a shared public entry point. Avoid direct set_text or open_file calls that bypass confirmation. Invalidate stale checks and label the old loaded file explicitly. Draft edits never replace the controller program. Preserve [the normal review sequence](../program-handoff.md) and independent explicit Load and Start actions.

## Delivery sequence

1. **Offline vertical slice.** Claude owns the form, job file and generator. Build one rectangular hole pattern first. Support single holes, rows and grids. Save, reopen, change pitch, compare and transfer to Edit with an unsaved buffer. Verify cancel preserves both drafts. Codex reviews output against the current interface. No new runtime dependencies.
2. **Common work.** Add bolt circles, facing and straight slots. Evaluate PB geometry against the [comparison plate](README.md) before adding rectangular and circular pockets and outside contours. Keep rectangular and circular features movable about a specified centre. Defer threading, arbitrary contours, adaptive paths and imported geometry.
3. **Decision trial.** Have an operator create and revise the same plate in FreeCAD and Conversational. Time from setup to reviewed program, count file transfers, corrections and unintended changes. Reuse the T1/T2/T1 plate and change only pocket depth from 0.125 to 0.150 inch. Compare unaffected geometry and tool order across both output units and both display modes. Require no unsupported blocks, no lost edits, no stale approval, and a matching selected digest. Claude runs the LinuxCNC SIM comparison before rollout. Jacob decides whether the time saved warrants expansion. Hardware qualification remains separate.
