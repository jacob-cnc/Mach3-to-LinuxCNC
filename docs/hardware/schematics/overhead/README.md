# 3040 overhead wiring

Open the [28-page PDF](3040-Overhead.pdf) for printing, download the [interactive map](3040-Overhead.html) for local use, or edit the [SVG](3040-Overhead.svg) in Inkscape. The [original PDF](../3040-Panel.pdf) remains available for terminal-face orientation. The [legend](../legend.md) has device notes and wire colors where known.

The toolbar stays above the drawing as you pan. Use + and - to zoom around the center of the visible area. The percentage is relative to the available map width. Fit all resets the selection, zoom and scroll position.

## From a Diagnostics ID

Select a Diagnostics ID in the HTML or append `#signal=M01` to its local URL. M01 highlights the X step lead and all four X scale wires. I10 includes both sides of Cycle Start and the pair return. A shared return or ribbon can still be present when the associated field position is open. Read the HOLD and No field wire lists before interpreting the highlighted paths. Select an individual wire to narrow the view.

## Tracing a wire

- Page 1 is a continuous vector map. Zoom in, or print pages 2 through 17 on A3 landscape at the same scale. Arrange A1 through A4 across the top, followed by B, C and D. Align green registration marks and overlap the margins. Tile addresses are independent of equipment tags.
- Pages 18 through 28 index the routes in order of the sheets crossed. Match an ID on a wire at the sheet edge to its continuation. The overlap may contain a bend. Follow the route inside the overlap before switching sheets.
- In the HTML select an ID or click a colored line. The view highlights related segments and fits the path. For example L01a also shows L01b through F1. P00.1 continues from handwheel HW1 A via XT2.14 and ribbon C3.14 to the Mesa 7I73 P2.14 input. Fit all clears the selection.
- Solid lines are proposed conductors, ribbon cores or the factory network link. White gaps at crossings indicate separate conductors. Only a numbered landing or explicit device joins a route. Colors distinguish nearby wires and do not specify insulation colors.
- Orange dashes represent pending review only. Do not install these connections from this drawing. Entries with no separate wire, including unfitted switches and the L07 summary, appear at lower left and in the index.

## Coverage and exclusions

All 152 E07 entries are accounted for. The overhead drawing includes 96 proposed wire segments, 74 ribbon positions, one PC Ethernet cable and 58 provisional segments. Some pending routes split at a breaker or a paired enable. The index also records 19 entries with no separate wire. Only the first two counts correspond directly to the conductor and ribbon schedules.

The layout is an expanded top view for tracing, with rotated distribution blocks and unfolded connector rows. The two edges of each XT row represent the same numbered terminal. Header pitch, cable lengths, cabinet dimensions, breaker sizing and connector handedness are outside this view. Verify the physical parts. The 7I95T serial return and power pairs still require a reviewed fan-out. Motor phase leads, VFD motor cable, internal stop circuitry and the internals of purchased cables have no approved point-to-point schedule. No terminal order is inferred for them. Both pumps remain manual.

## Maintenance

Run python -B tools/overhead.py from the repository root with Python 3.11 and PyMuPDF. Source data comes from paths.csv, wire-ends.csv, ribbons.csv and power.py. The generator checks route coverage, terminal matches and orthogonal segments. Save hand edits to a separate SVG before regeneration. Wire groups have stable wire IDs. To refresh only the interactive page from the existing SVG, run `python -B tools/overhead_view.py`. The existing QElectroTech project is maintained separately.
