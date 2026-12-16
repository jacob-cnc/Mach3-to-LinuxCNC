# 3040 electrical drawings | Review J

[Wiring legend by device, pin and bus](legend.md)

## P3.1 migration worksheet

Use [migration.csv](migration.csv) alongside the [equipment decisions](../exceptions.csv), [survey](../survey.md) and [legend](legend.md). The first six columns reproduce paths.csv, including all 68 HOLD rows. A plan describes intended scope only. HOLD always remains open. A path may represent part of a cable, several segments or a cross-reference. Do not order wire from these counts.

| Plan | Paths | Treatment |
| --- | ---: | --- |
| New | 95 | Budget new cabinet or panel interfaces, including the three scale mating harnesses. Existing equipment may remain. |
| Reuse candidate | 3 | Only the field legs at X+, Y+ and Z+ are candidates. No existing conductor has been accepted. |
| Trace | 16 | Preserve the review boundary for inlet, bonding, independent stop chain and manual pumps. Identify existing circuits and evidence before deciding. |
| Conditional | 25 | Resolve the listed survey first. I17, C17 and C15 remain conditional even where their drawing state is Proposed. |
| Unused | 12 | Leave absent switch inputs, unused return and unassigned spindle and pump functions unallocated. |
| Reference | 1 | L07 describes C1 on E06C. Do not count an extra panel feeder. |

### Legacy equipment and wiring

Record any previous controller, PC interface, breakout, adapter or superseded step, direction and spindle command leads in a private retirement list. These are candidates for exclusion from the new design only if actually present. Record each old ID, both endpoints, shared functions, replacement path or reason for no replacement, photo reference, rollback location and reviewer decision. Keep any shared or unidentified circuit unresolved. Retain the motor cables, VFD motor connection, cooling arrangements and stop chain in the survey even when a controller drawing omits their internal details. Spare terminals do not establish which legacy wires can be removed. No physical removal is authorized by this draft.

Copy the worksheet outside Git and import columns as text. Fill the final three fields there. For split paths link to the conductor survey below. Review ribbon cores separately. Run `python -B tools/migration_sheet.py` after drawing edits. Use `--output NEW.csv` for a fresh blank. The check rejects missing, duplicate and unmapped path IDs and detects changed drawing fields. Reassess plan decisions manually when endpoints change.

## P1.2 and P5.1 conductor survey

Copy the [blank CSV](conductors.csv) outside the checkout. Review J has 84 proposed paths, including 12 split at a contact or fuse, giving 96 drawing IDs. All 68 HOLD paths are excluded. These are drawing references only. A drawn conductor can span interfaces. The C2/C3 breakout details still require the separate [ribbon record](ribbons.csv). Keep extra physical segments, spares and discrepancies in the private evidence linked from each row.

Import all columns as text. Preserve the first seven columns. For each observed conductor record the cable and core IDs, actual labels at both ends, shared common ID or `none`, and a private evidence ID. Use a unique wire ID and core `single` for a standalone lead. Use `?` for unknowns. Enter `match` only after independent comparison. Use `difference` with evidence and notes for a discrepancy, including an absent connection. Do not change the drawing fields to force agreement.

Run `python -B tools/conductor_review.py PRIVATE/survey.csv` from main. Exit 1 means open items or differences. Exit 2 indicates invalid records, including repeated cable/core combinations. Exit 0 describes reported matches only. The checker cannot interpret physical labels, verify observations or release work.

After a drawing change, run `python -B docs/hardware/schematics/qet/check.py` and generate a new blank file with `python -B tools/conductor_review.py PRIVATE/new.csv --template`. Review the changes before updating the tracked blank. Retain earlier survey records against their original revision.

[Review J PDF](qet/3040-Review-J.pdf) · [Native QElectroTech master](qet/3040.qet) · [Review instructions](qet/README.md). E07 tracks J. See [power allocations](power.md). The earlier PDF and Draw.io files below remain archived at A.

## Archived Issue A

[Review PDF](mill.pdf) · [Editable diagrams.net pages](mill.drawio) · [E07 path index](connections.md) · [CSV](paths.csv)

**For review only.** The [Mesa manuals](../../../reference/mesa/manuals/) establish connector functions. The [candidate pin report](../firmware.md) establishes one possible routing. Neither establishes the installed wiring. Compare the [photos](../photos/), [survey](../survey.md), [I/O register](../io-register.md), [panel parts](../panel-bom.md) and [load budget](../bom-loads.md) before accepting any circuit.

| Pages | Review focus |
| --- | --- |
| E00–E02B | Survey incoming power and protective earth. Verify logic and field supplies, branch ratings, returns and cable drop. |
| E03 | Trace existing stop and reset independently of the controller. Confirm auxiliary contact availability. |
| E04 | Map physical driver labels to axes. Validate common-positive inputs and enable behavior. |
| E05A–B | Verify PWM routing, analog reference and disabled state. Resolve run isolation and both cooling loads. |
| E06A–B | Confirm each switch type, polarity and shared common. Verify Start, Pause and separate probe sources. |
| E06C–F | Check Smart Serial pairs, wheel supply, selector throws and analog endpoints. |
| E07 | Match each path to the hardware. Split paths into individual wires and terminal positions after tracing. |

Teal paths are proposals. Amber gaps reserve unresolved interfaces. NO and NC show assumed contacts at rest. A path may span multiple conductors or a whole interface. Do not print wire labels from these IDs yet. Repeated rails are shared nodes. L07 summarizes C1.7 and C1.8. The X5 and X24 tags denote distribution groups, not selected terminal parts.

## Editing and release

Use the [native QElectroTech project and conventions](qet/README.md) for review J. Freeze the issue A drawings for comparison.

For each revision reconcile drawings and E07 together. Record actual device, terminal, wire ID, cable core, gauge, protection, verification date and reviewer. Preserve redlines separately. No physical commissioning or safety sign-off is implied.
