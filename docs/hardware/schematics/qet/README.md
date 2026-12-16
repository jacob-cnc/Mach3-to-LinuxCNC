# QElectroTech | 3040 review H

**Current master** — Sheet E04B adds LSX, LSY and LSZ on TB1. The first 15 sheets retain their G revisions. See the [feedback design](../../linear-scales.md). The historical G PDF omits E04B.

[Wiring legend by device, pin and bus](../legend.md)

Open [3040.qet](3040.qet) directly. Its project collection embeds all definitions. The [symbol library](symbols/) holds standalone copies for reuse. The previous PDF and diagrams.net sheets remain the issue A reference. Do not use either revision for construction.

[Review H PDF](3040-Review-H.pdf) retains the native G export with its original folio numbering and appends a separately rendered E04B from QET data. The PDF text check covers all 16 sheets. Native H editor round-trip and export remain pending.

## Historical review G print copy

[Open the 15-sheet landscape PDF](3040-Review-G.pdf). QElectroTech 0.100.0 exported all folios on A4 with borders, title blocks, conductor colors and fit to page. The printed review exposed a selector label touching contact 4 on E06E. Both selector labels now sit between rows. All 15 pages were rendered again with Poppler and inspected. No electrical connections changed.

After each export, run `python -B check_pdf.py` here with PyMuPDF installed. The check matched 15 ordered titles, 218 annotations and 97 conductor IDs on their respective sheets. It checks text presence and orientation only. Inspect the rendered pages separately for line placement and clipping. The PDF remains for design review only.

## Review G decisions

The [switch evidence update](../../io-register.md#axis-switch-evidence) changes annotations only. E06A reserves separate paths for estimating capacity. The six documented limits may share inputs by axis. I06–I08 are undocumented home switch reservations, including the Z provision on E06B. E03 identifies the corresponding C09 reference. The legend flags these reservations at each endpoint. The original E07 route IDs remain searchable while F06 is open.

[Protection schedule](../power.md#protection-schedule) covers QF0–4 DIN provisions on E01 and five inline fuse symbols on E02. The fuse path suffixes a and b mean source and load respectively. AC gaps are intentional. No drive DC protection choice is implied.

[Power map](../power.md) covers E00, E01, E01B, E02 and E02B. The first folio is a functional overview symbol with no netlist connections. Orange gaps preserve pending mains and drive decisions. Keep the overview and power.py allocation table aligned with E07 when editing.

Keep this project, its embedded symbols, standalone library and both E07 schedules in the same commit whenever circuit assignments change. Run the checker before publishing. Preserve manual edits in the native master.

- Both pumps are manual. AC6 and AC7 are survey references. O04, O05 and I15 are spare.
- E02 and E06 use the [owner candidates](../../panel-selections.md). Two LED rings and four reserved selector contacts remain open. The four live candidate throws retain their existing functions.
- Existing PDF and Draw.io pages cannot be used to interpret G.
- The checker compares both endpoints on all 61 HOLD rows, including the specific open lug on a multi-terminal symbol. Run without Python optimization so the checks stay enabled. A matching drawing does not establish physical continuity.

## Native save and reopen

On 2026-12-15 QElectroTech on Windows opened a disposable copy of the [3cdebb9 master](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/3cdebb9/docs/hardware/schematics/qet/3040.qet). E00, E06A and E06B were inspected in the editor. The updated reservation notes fit below the terminal rows on E06A and E06B. Save As to a second file, close and reopen retained all 15 folios.

Run `python -B roundtrip.py PATH_TO_SAVED_COPY` from this folder after a native Save As. The original master stays in the repository. The comparison matched these records on the saved copy.

| Record | Count | Compared fields |
| --- | ---: | --- |
| Folios | 15 | Order and title |
| Placed elements | 279 | Folio, UUID, symbol reference, position and orientation |
| Conductors | 97 | Folio, number, formula, display flag and both element and terminal IDs |
| Text annotations | 218 | Folio, position, rotation and text after removing rich text markup and normalizing whitespace |

The 250 symbol definitions checked by `check.py` can be placed more than once. The native copy comparison does not check symbol internals, conductor routing geometry, fonts, print scale or every rendered sheet. Use it alongside the master checks. The save and reopen trial predates the E06E label adjustment. Physical verification remains open.

## Sheet and symbol conventions

- Begin panel review on E06B (cycle contacts), then C (serial), D (wheels), E (selectors) and F (overrides). E01 through E06A cover the rest of the cabinet. E07 remains the [path schedule](../paths.csv).
- A1 is the 7I95T, A2 the SPINX1A and A3 the 7I73. Connector numbers belong to their device. Panel signal IDs are independent of connector numbering.
- Use contact_NO and contact_NC for de-energized contacts, wheel_AB for quadrature, selector_1P6T for single-pole selectors and pot_10k for the three-lug overrides. Symbols show function. Check purchased terminal markings separately.
- The other definitions are endpoint blocks. File prefixes in and out describe right and left placement only. Repeated rail blocks refer to the same distribution group by name. They are separate drawing objects, so a CAD netlist cannot establish shared continuity across sheets.
- Teal conductors carry the path ID. Lowercase a and b distinguish the two sides of a contact. Amber HOLD text marks a deliberate gap. Keep unverified interfaces open. Preserve original IDs on revisions.
- Edit the native file, update standalone definitions and E07 together, then run python -B check.py from this folder. The checker verifies terminal references, straight row alignment, IDs, single-port labels, panel lugs, contact continuity through the same symbol, contact type and library consistency. It cannot establish electrical compatibility. Review changes after native save and reopen, then export all folios landscape and inspect before issuing a new PDF.
