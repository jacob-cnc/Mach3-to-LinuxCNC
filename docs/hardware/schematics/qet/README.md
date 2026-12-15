# QElectroTech | 3040 review B

Open [3040.qet](3040.qet) directly. Its project collection embeds all definitions. The [symbol library](symbols/) holds standalone copies for reuse. The previous PDF and diagrams.net sheets remain the issue A reference. Do not use either revision for construction.

## Sheet and symbol conventions

- Begin panel review on E06B (cycle contacts), then C (serial), D (wheels), E (selectors) and F (overrides). E01 through E06A cover the rest of the cabinet. E07 remains the [path schedule](../paths.csv).
- A1 is the 7I95T, A2 the SPINX1A and A3 the 7I73. Connector numbers belong to their device. Panel signal IDs are independent of connector numbering.
- Use contact_NO and contact_NC for de-energized contacts, wheel_AB for quadrature, selector_1P4T for single-pole selectors and pot_10k for the three-lug overrides. Symbols show function. Check purchased terminal markings separately.
- The other 154 definitions are endpoint blocks. File prefixes in and out describe right and left placement only. Repeated rail blocks refer to the same distribution group by name. They are separate drawing objects, so a CAD netlist cannot establish shared continuity across sheets.
- Teal conductors carry the path ID. Lowercase a and b distinguish the two sides of a contact. Amber HOLD text marks a deliberate gap. Keep unverified interfaces open. Preserve original IDs on revisions.
- Edit the native file, update standalone definitions and E07 together, then run python -B check.py from this folder. The checker verifies terminal references, straight row alignment, IDs and library consistency. It cannot establish electrical compatibility. Review changes after native save and reopen, then export all folios landscape and inspect before issuing a new PDF.
