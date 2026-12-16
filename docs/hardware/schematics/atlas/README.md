# 3040 panel wiring atlas

Open the [PDF](3040-Panel.pdf) with bookmarks for A3 landscape printing. Download the [HTML](3040-Panel.html) and open locally to trace wires. Click an underlined path such as LSX.3, or search for a terminal such as XT2.14. Clear the search for all sheets. Open the [editable file](3040-Panel.drawio) in diagrams.net. Each sheet has its own tab. Lines and shapes are independent, so move the associated lines when relocating components.

Start at A00 for cabinet placement, A01 and A02 for Mesa terminals, A03 for buses and supplies, A04 for operator devices and A05 for the axis connections. C2 and C3 show the expected ribbon continuity. E sheets give individual endpoints. Follow P00.1 from HW1 A on E06D to XT2.14, then use C3 to find P2.14 on the 7I73.

The [legend](../legend.md) carries device notes. Dashed routes are proposals. Gaps marked HOLD include spare and unverified routes. L07 summarizes C1.7 and C1.8. The 152 schedule entries include 84 proposed paths with 96 wire segments and 68 holds. The two ribbon maps show 74 positions separately.

## Drawing limits

Component-side connector layouts follow the [7I95T](../../../../reference/mesa/manuals/7i95tman.pdf), [7I73](../../../../reference/mesa/manuals/7i73man.pdf) and [SPINX1A](../../../../reference/mesa/manuals/spinx1aman.pdf) board drawings. Spacing is expanded for legibility. The bus fronts use the owner's example, with output counts from the power schedule. Cabinet placement, PSU keys, operator devices and field terminations are illustrative. No dimensions or mounting clearances are certified.

This is a review set. Physical harness continuity, motor phases, spindle leads, protection, bonding and stop circuitry require confirmation. Factory Ethernet cabling is shown as one link. Unspecified internals and undocumented conductors are outside the wire schedule. Both pumps remain manual.

## Maintain the set

From the repository root run `python -B tools/panel_atlas.py` with PyMuPDF installed. It reads paths.csv, wire-ends.csv, ribbons.csv and the legend and power modules in the parent directory. Update those schedules and the generator for lasting revisions. Save manual draw.io edits under a separate name before regenerating, since generation replaces all three exports. The QElectroTech project is maintained separately.
