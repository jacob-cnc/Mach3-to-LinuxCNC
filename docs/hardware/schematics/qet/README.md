# QElectroTech | 3040 review C

[Wiring legend by device, pin and bus](../legend.md)

Open [3040.qet](3040.qet) directly. Its project collection embeds all definitions. The [symbol library](symbols/) holds standalone copies for reuse. The previous PDF and diagrams.net sheets remain the issue A reference. Do not use either revision for construction.

## Review C decisions

Keep this project, its embedded symbols, standalone library and both E07 schedules in the same commit whenever circuit assignments change. Run the checker before publishing. Preserve manual edits in the native master.

- E01 and E05B show manual spindle cooling and a separate K3 load interface for the machining pump. O04 and I15 are spare. K3 is unresolved pending pump and driver specifications.
- E02 and E06 use the [owner candidates](../../panel-selections.md). Two LED rings and four reserved selector contacts remain open. The four live candidate throws retain their existing functions.
- Existing PDF and Draw.io pages cannot be used to interpret C.

## Sheet and symbol conventions

- Begin panel review on E06B (cycle contacts), then C (serial), D (wheels), E (selectors) and F (overrides). E01 through E06A cover the rest of the cabinet. E07 remains the [path schedule](../paths.csv).
- A1 is the 7I95T, A2 the SPINX1A and A3 the 7I73. Connector numbers belong to their device. Panel signal IDs are independent of connector numbering.
- Use contact_NO and contact_NC for de-energized contacts, wheel_AB for quadrature, selector_1P6T for single-pole selectors and pot_10k for the three-lug overrides. Symbols show function. Check purchased terminal markings separately.
- The other definitions are endpoint blocks. File prefixes in and out describe right and left placement only. Repeated rail blocks refer to the same distribution group by name. They are separate drawing objects, so a CAD netlist cannot establish shared continuity across sheets.
- Teal conductors carry the path ID. Lowercase a and b distinguish the two sides of a contact. Amber HOLD text marks a deliberate gap. Keep unverified interfaces open. Preserve original IDs on revisions.
- Edit the native file, update standalone definitions and E07 together, then run python -B check.py from this folder. The checker verifies terminal references, straight row alignment, IDs, single-port labels, panel lugs, contact continuity through the same symbol, contact type and library consistency. It cannot establish electrical compatibility. Review changes after native save and reopen, then export all folios landscape and inspect before issuing a new PDF.
