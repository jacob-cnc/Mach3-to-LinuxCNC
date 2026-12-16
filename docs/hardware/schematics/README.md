# 3040 electrical drawings | Review H

[Wiring legend by device, pin and bus](legend.md)

## P1.2 and P5.1 conductor survey

Copy the [blank CSV](conductors.csv) outside the checkout. Review H has 91 proposed paths, including 18 split at a contact or fuse, giving 109 drawing IDs. All 61 HOLD paths are excluded. These are drawing references only. A drawn conductor can span interfaces. The C2/C3 breakout details still require the separate [ribbon record](ribbons.csv). Keep extra physical segments, spares and discrepancies in the private evidence linked from each row.

Import all columns as text. Preserve the first seven columns. For each observed conductor record the cable and core IDs, actual labels at both ends, shared common ID or `none`, and a private evidence ID. Use a unique wire ID and core `single` for a standalone lead. Use `?` for unknowns. Enter `match` only after independent comparison. Use `difference` with evidence and notes for a discrepancy, including an absent connection. Do not change the drawing fields to force agreement.

Run `python -B tools/conductor_review.py PRIVATE/survey.csv` from main. Exit 1 means open items or differences. Exit 2 indicates invalid records, including repeated cable/core combinations. Exit 0 describes reported matches only. The checker cannot interpret physical labels, verify observations or release work.

After a drawing change, run `python -B docs/hardware/schematics/qet/check.py` and generate a new blank file with `python -B tools/conductor_review.py PRIVATE/new.csv --template`. Review the changes before updating the tracked blank. Retain earlier survey records against their original revision.

[Review H PDF](qet/3040-Review-H.pdf) · [Native QElectroTech master](qet/3040.qet) · [Review instructions](qet/README.md). E07 tracks H. See [power allocations](power.md). The earlier PDF and Draw.io files below remain archived at A.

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

Use the [native QElectroTech project and conventions](qet/README.md) for review H. Freeze the issue A drawings for comparison.

For each revision reconcile drawings and E07 together. Record actual device, terminal, wire ID, cable core, gauge, protection, verification date and reviewer. Preserve redlines separately. No physical commissioning or safety sign-off is implied.
