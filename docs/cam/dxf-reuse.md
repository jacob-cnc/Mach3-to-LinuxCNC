# DXF cleanup reuse review

Planning review of [DXF-Tooling c779a7f](https://github.com/jacob-cnc/DXF-Tooling/tree/c779a7f). Source and fixture inspection only. No runtime compatibility claim. [Agreed ownership](conversational.md#dxf-workflow-evidence) puts imported geometry in the native job and retains layers and source information.

## Agreed selection and import behavior

The active operation chooses the initial selection mode. Provide a visible override for individual entities, connected chains, tangent chains, closed regions, window or crossing selection, matching diameters, layers and coordinate-table points. Highlight candidates before committing. Allow the operator to choose the continuation at a fork.

| Context | Preferred target |
| --- | --- |
| Drill | Whole circles and points |
| Pocket | Enclosed regions with nested islands highlighted |
| Profile | Connected boundaries |
| Engrave | Open or closed curves and text |
| Draw | Individual entities |

Keep a circle as one native feature. Derive selectable arc spans from intersections without duplicating the circle as additional machining geometry. When targets coincide, hover highlights the preferred candidate. Offer a compact chooser with type, layer and distinguishing dimensions. Highlight each candidate on the canvas as it is browsed. Provide a click or tap equivalent for touch. Only the confirmed target enters the selection. A single hit needs no chooser.

Include mirror alongside rotate and origin placement during import. Preview the reflection axis and resulting orientation on an asymmetric part. Apply the accepted transform once and preserve the source transform for review. Check arc sweep, bulge direction and island containment after reflection and reopen.

**Physical tolerance.** Limit DXF cleanup and curve approximation deviation from source geometry to **0.002 mm or less** after unit conversion, across all cleanup stages combined. Use full precision when converting that limit to inches. Preserve exact geometry where possible. Flag a fit whose bound cannot be established. Do not silently bridge gaps, merge distinct features or accept a sampled fit as a guaranteed bound. Screen hit radius is measured in pixels and cannot alter geometry. This limit describes imported geometry only.

## Reuse map

| Source | Reuse candidate | Mill-specific work |
| --- | --- | --- |
| [editgeom.py](https://github.com/jacob-cnc/DXF-Tooling/blob/c779a7f/dxfclean/editgeom.py) | Pure point-to-segment and arc distances, sweep tests, chain vertices, splitting and bulge conversion | Convert native IDs and oriented edges to the helper inputs. Keep screen pick radius separate from model tolerance. |
| [core.py](https://github.com/jacob-cnc/DXF-Tooling/blob/c779a7f/dxfclean/core.py#L446) | Intersection math, per-layer line overlap merging, line, arc and circle splitting | Carry source IDs through every split and merge. Arc deduplication currently ignores layers. Limit intersections to relevant geometry. |
| [arcfit.py](https://github.com/jacob-cnc/DXF-Tooling/blob/c779a7f/dxfclean/arcfit.py#L227) | Line, arc and biarc fitting | Report approximations. Sampling, a straight fallback and a recursion limit mean a requested deviation is no guarantee. Flag unresolved fits. |
| [joinseg.py](https://github.com/jacob-cnc/DXF-Tooling/blob/c779a7f/dxfclean/joinseg.py#L90) | Endpoint ordering, reversal, branch and leftover detection | Longest chain can omit a branch. Highlight alternatives at a fork before accepting a boundary. |
| [points.py](https://github.com/jacob-cnc/DXF-Tooling/blob/c779a7f/dxfclean/points.py#L90) | Center, quadrant, intersection and vertex extraction, point table and CSV formatting | Feed existing geometry once. Preserve native POINT markers via the extra input. Keep display numbers separate from persistent IDs. |
| [editops.py](https://github.com/jacob-cnc/DXF-Tooling/blob/c779a7f/dxfclean/editops.py#L113) and [selection.py](https://github.com/jacob-cnc/DXF-Tooling/blob/c779a7f/dxfclean/selection.py) | Joined edges and selectable seams as an interaction model | Replace mutations of DXF modelspace and GUI list indices with native edit commands, undo and shared-feature review. |
| [app.py](https://github.com/jacob-cnc/DXF-Tooling/blob/c779a7f/app.py) | Reference for box selection, deselection, highlighting and point lookup | Build Qt interactions in the existing GUI. Keep Tk, Matplotlib and standalone file management outside the mill runtime. |

## Why a direct clean-and-reload import loses information

- [The collector](https://github.com/jacob-cnc/DXF-Tooling/blob/c779a7f/dxfclean/core.py#L521) accepts LINE, ARC, CIRCLE and SPLINE. Other types are dropped with warnings. The join tool itself emits LWPOLYLINE. Reopening joined files through this path can therefore lose the contour.
- A centerline crossing a hole can split its CIRCLE into arcs. Preserve the native circle for diameter selection. Derive split edges for chaining only where needed. Keep annotations and construction lines out of automatic contour cleanup by default.
- [Output reconstruction](https://github.com/jacob-cnc/DXF-Tooling/blob/c779a7f/dxfclean/core.py#L848) creates new entities. Record original handles and block instance paths before reconstruction. One source may yield several edges and several duplicates may contribute to one edge.
- Tolerances are in drawing units. A fit tolerance of 0.005 in an inch file equals 0.127 mm. Normalize once before applying physical tolerances. The library defaults to flattening splines unless arc fitting is explicitly enabled.

## Import sequence

1. Read modelspace with ezdxf. Inventory units, layers, entity types and unsupported items. Ask for units when ambiguous. Allow layer filtering before cleanup.
2. Retain source file identity, original layer, handle, block instance path and conversion history. Expand planar [polyline bulges](https://ezdxf.readthedocs.io/en/stable/dxfentities/lwpolyline.html) and supported [block references](https://ezdxf.readthedocs.io/en/stable/dxfentities/insert.html) with their transforms. Flag nonplanar geometry, unsupported transforms, clipped blocks and external references. [Recursive decomposition](https://ezdxf.readthedocs.io/en/stable/disassemble.html) alone loses hierarchy and ignores clipping.
3. Preview origin, rotation and optional mirror together. Convert to native geometry. Preserve analytic circles and arcs. Keep source text as reference unless explicitly converted for engraving. Never infer drilling intent from a point marker.
4. Show a compact change summary with selectable problem locations. Apply approved cleanup to editable geometry. Use a derived edge graph for contour selection. Require closed loops only where the operation needs them. Validate holes and islands, offer same-diameter selection and keep unrelated defects local.
5. Save a self-contained project. Export selected or complete geometry via a new ezdxf writer using native entities, units and layer names. Reopen without the original DXF. Compare geometry, layers and orientation independently of regenerated DXF handles.

## Packaging and focused acceptance

Prefer a versioned shared geometry package maintained in DXF-Tooling. Its [package initializer](https://github.com/jacob-cnc/DXF-Tooling/blob/c779a7f/dxfclean/__init__.py) imports [render.py](https://github.com/jacob-cnc/DXF-Tooling/blob/c779a7f/dxfclean/render.py#L16), which forces Matplotlib Agg. Separate that dependency before importing even individual submodules. Confirm reuse rights before distributing shared code. No root license file was found at the reviewed revision.

Raw entity counts from the [existing fixtures](https://github.com/jacob-cnc/DXF-Tooling/tree/c779a7f/fixtures) and [clean example](https://github.com/jacob-cnc/DXF-Tooling/tree/c779a7f/examples) suggest a small acceptance set.

| Case | Evidence to check after approval |
| --- | --- |
| Delrin peg | Six input lines become nine in the clean example. Both contain two arcs and one circle. Compare actual endpoints and connectivity too. |
| Hex tool | Account for all 23 source circles and 13 POINT markers even after overlap cleanup. |
| Spline fixture | Trace all four splines and ten POINT markers. Compare mm and equivalent inch files. |
| New round trip | Join a line and arc into a closed polyline, export, reopen and check the curved edge and closing segment. |
| New multi-feature fixture | Repeat a block on two placements, overlap arcs on different layers, cross a hole with a centerline and include a fork. Verify layer filtering, source identity, hole selection and branch choice. |
| Mirrored inch and mm pair | Check the same asymmetric profile in both units. Verify orientation and the 0.002 mm maximum deviation. Pick a whole hole and then one coincident arc through the override. Confirm exactly one target each time. |
