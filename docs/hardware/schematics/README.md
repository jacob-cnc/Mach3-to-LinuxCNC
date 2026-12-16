# 3040 electrical drawings | Review K

[E06B measurement interfaces](../measurement-inputs.md) | K adds WP500 and AURSNICO lead assignments. Select I12 or I13 in the overhead viewer. The standalone first PDF is an archived snapshot. Use the atlas for current connections.

[Overhead wiring](overhead/README.md) | [Continuous map and print tiles](overhead/3040-Overhead.pdf) | [Editable SVG](overhead/3040-Overhead.svg) | [Interactive trace](overhead/3040-Overhead.html) | [Original first PDF](3040-Panel.pdf)

[Panel wiring atlas](atlas/README.md) | [PDF](atlas/3040-Panel.pdf) | [Editable draw.io](atlas/3040-Panel.drawio) | [Offline HTML](atlas/3040-Panel.html)

[Wiring legend by device, pin and bus](legend.md) · [Excel-compatible device list](legend.csv)

Filter the CSV by Device, Local pin or point, or Path. For example, filter Device to A1 for the 7I95T. Filter Path to LSX.3 to compare the scale and controller endpoints. Rows repeat a path for each component involved. Use the conductor worksheet for wire counts. Proposed and HOLD entries remain unverified. Read Via or function and Device notes before interpreting the endpoints. Regenerate both legends with `python -B legend.py --write` from this directory.

### Find a Diagnostics signal in the CSV

Filter **Diagnostics IDs** with **Contains** using the full register ID, including the leading zero. **Register roles** follows the same order as the IDs. A blank cell means no direct link to a Diagnostics row. Use the State column for wiring status.

| Filter | Related paths |
|---|---|
| I10 | Cycle Start contact legs I10a and I10b, plus C11 shared with I11 |
| I01 | X positive limit and home contact legs I01a and I01b, plus C01 |
| M01 | X step and LSX.1 through LSX.4 feedback references shared with M02 |

These IDs identify rows in the Diagnostics signal table. The F12 inspection codes label GUI controls. For example, M01 identifies the X step signal, while the M prefix on the inspection overlay refers to the Manual tab. A shared feedback reference describes what the GUI displays and does not imply a direct wire to a step terminal.

Open the [offline wiring finder](finder.html) in a browser. Download the raw HTML first if viewing on GitHub. Choose a signal from **All Diagnostics IDs** to include every related drawing path, including common returns. For example, select M01 to see the step path and four X feedback paths. Choose sheet E04B to keep only feedback, then search QA0 to isolate LSX.3. Reset restores the full schedule. The signal filter uses exact register IDs and the printed result count includes the selection.

Search a terminal, conductor ID, function or device. All search terms must match the same path. For example, TB6.16 returns both legs of Cycle Start, XT1.11 shows the breakout and 7I73 header, and TB4.13 shows both proposed return branches. Filter by sheet or state and print just the visible paths. A HOLD row has no proposed conductor ID.

### Open one signal directly

Append `#signal=M01` to the local finder URL to start with X step and feedback. Use the exact uppercase Diagnostics ID. An unknown ID initially hides all paths and displays a warning. Reset clears the filters.

[Optional Diagnostics shortcut](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/ecaf8ef033ddc6b457410173ee19330ac15c1afd) requires the GUI patch and a matching finder.html beside diagnostic-wiring.json. When the double-click hint appears, select a register row for the inline trace or double-click it to open the filtered local page. Standalone GUI builds without the finder retain inline traces. The embedded digest checks trace version consistency only.

<a id="review-j-hold-filters"></a>

### Review K hold filters

Use the state dropdown in [the finder](finder.html) to select a HOLD topic. Add a sheet or terminal search and print the filtered list. Each held path has one topic and a review note. The 68 rows are drawing paths, not 68 missing wires or independent decisions. For example L07 summarizes C1.7 and C1.8.

| Topic | Paths | Scope |
| --- | ---: | --- |
| Cabinet and axes | 31 | Supply, bonding, drive branches, independent stop and drive enable review |
| Spindle | 7 | Supply choice, bonding, run and fault interfaces |
| Manual pumps | 2 | Existing pump supplies and manual switches |
| Future panel | 6 | 7I73 and wheel supply review |
| Optional interfaces | 6 | Aggregate drive status, button rings, probe and setter interfaces |
| Unused or reserved | 16 | Unfitted switches, unused return, spare contacts and reserved selector throws |

These groups organize the review. They grant no release and do not change the 84 proposed paths. Optional features can still require an explicit decision about the unused interface. The 31 cabinet and axis rows include the spindle stop review. For the absent panel, keep wheel validity false. Run `python -B tools/wire_finder.py` to detect unclassified or duplicate HOLD entries.

For the axis position rows in Diagnostics, search `x-pos-cmd` or `x-pulse-estimate` for the two E04 drive paths. Search `x-pos-fb` for all four E04B scale conductors. Substitute y or z for the other axes. These are HAL cross-references. The command and pulse estimate do not have their own physical terminals.

Search the [diagnostic index](legend.md#diagnostic-index) by signal role or ID with **All sheets** and **All states** selected. A search for `cycle-start` returns I10 and the C11 return shared with Pause. Searching `spindle-enable` finds both O00 legs. Search `x-scale-counts` or `x-pos-fb` for the four X readhead paths. The separate `mpg-x` handwheel group includes a held path. State filters can hide part of a circuit. These references describe proposed signals and cannot verify the loaded HAL or physical connections.

After a drawing or register revision, refresh the wire-end schedule first, then run `python -B tools/wire_finder.py --write` from the repository root. The QET check rejects a stale finder.

The [closed-loop trace](legend.md#closed-loop-axis-trace) connects E04B scale references to E04 drive terminals. Run `python -B docs/hardware/schematics/legend.py --hal GUI_ROOT/config/live/hm2-7i95t.hal` from main to check 21 axis signal endpoint sets, the shared permit, gate inputs and 12 mode and scale assignments. The [enable trace](legend.md#drive-enable-trace) distinguishes the fragment from the LIVE template. Only LIVE includes the extra gate input, request aggregation and three SSR endpoints. A literal forced permit or new permit writer in either axis file requires review. The same command checks the [panel defaults](legend.md#cabinet-buttons-and-panel-defaults) against the adjacent industry-mill-live.ini and no-panel.hal and checks both cabinet button inputs. It reads literal assignments without loading HAL. Extra endpoints require review. This does not verify firmware pin assignments, signal polarity, physical wiring or performance.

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

## P3.2 wire ends and access

Filter [wire-ends.csv](wire-ends.csv) by BOM tag or drawing ID. Each proposed conductor has two rows. Keep the same drawing ID at both ends, including any lower-case suffix. Side A or B identifies the drawing end only. For example, P00.1 runs from HW1 A to the XT2.14 screw. C3 continues the connection to A3 P2.14. The ribbon is a separate assembly. Do not count a second individual wire to the board.

The 192 references cover 96 drawing conductors. They exclude the 68 HOLD paths and do not establish physical label quantities. Preserve room to read the tag and inspect each end, including the fuse holder side. Where a drawn connection spans a harness or an adapter, assign each actual segment its own cable and core record before printing labels. The [diagnostic index](legend.md#diagnostic-index) connects the logical IDs to paths and shared returns. Use [E04B](../linear-scales.md) for scale feedback separately from handwheels.

| Area | Drawing allowance | Open access checks |
| --- | --- | --- |
| XT1 and XT2 | 10 and 12 proposed screw positions respectively. XT2 has four additional held positions. The remaining 48 ribbon positions have no field assignment. | [XT1](../panel-bom.md#ribbon-breakouts) body estimate 113 × 87 × 53 mm. Measure XT2 and allow space for connector keys, clips, cable bend and screw access on both. |
| C1 | Six proposed cores, two held. C1.4 and C1.5 share TB4.13. C1.7 and C1.8 reference TB4.18 on hold. | Reserve C1-ADAPT in the [ledger](../exceptions.csv) until termination method, enclosure footprint and service access are reviewed. No assumption of two cores per clamp. |
| Linear feedback | Three DE9 mating sets and 12 A1 TB1 positions. No additional X5 outlet. | Check head cable reach, backshell and plug removal, strain relief and access to terminal labels. |
| Protection | Five inline control fuse holders. DIN breakers and mains terminals remain outside this proposed-only list. | Reserve holder opening and replacement space, cable support and identification at both ends. Keep the [power review](power.md) separate. |

Run `python -B tools/migration_sheet.py`, `python -B tools/wire_ends.py`, `python -B tools/exception_review.py` and `python -B docs/hardware/schematics/qet/check.py` from the repository root. Use `tools/wire_ends.py --output NEW.csv` for a new copy. Verify the physical enclosure and service clearances separately under F01, F07, F08 and F09.

## P1.2 and P5.1 conductor survey

Copy the [blank CSV](conductors.csv) outside the checkout. Review K has 84 proposed paths, including 12 split at a contact or fuse, giving 96 drawing IDs. All 68 HOLD paths are excluded. These are drawing references only. A drawn conductor can span interfaces. The C2/C3 breakout details still require the separate [ribbon record](ribbons.csv). Keep extra physical segments, spares and discrepancies in the private evidence linked from each row.

Import all columns as text. Preserve the first seven columns. For each observed conductor record the cable and core IDs, actual labels at both ends, shared common ID or `none`, and a private evidence ID. Use a unique wire ID and core `single` for a standalone lead. Use `?` for unknowns. Enter `match` only after independent comparison. Use `difference` with evidence and notes for a discrepancy, including an absent connection. Do not change the drawing fields to force agreement.

Run `python -B tools/conductor_review.py PRIVATE/survey.csv` from main. Exit 1 means open items or differences. Exit 2 indicates invalid records, including repeated cable/core combinations. Exit 0 describes reported matches only. The checker cannot interpret physical labels, verify observations or release work.

After a drawing change, run `python -B docs/hardware/schematics/qet/check.py` and generate a new blank file with `python -B tools/conductor_review.py PRIVATE/new.csv --template`. Review the changes before updating the tracked blank. Retain earlier survey records against their original revision.

[Review K PDF](qet/3040-Review-K.pdf) · [Native QElectroTech master](qet/3040.qet) · [Review instructions](qet/README.md). E07 tracks K. See [power allocations](power.md). The earlier PDF and Draw.io files below remain archived at A.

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

Use the [native QElectroTech project and conventions](qet/README.md) for review K. Freeze the issue A drawings for comparison.

For each revision reconcile drawings and E07 together. Record actual device, terminal, wire ID, cable core, gauge, protection, verification date and reviewer. Preserve redlines separately. No physical commissioning or safety sign-off is implied.
