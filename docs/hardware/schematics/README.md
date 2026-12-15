# 3040 electrical drawings | Review G

[Wiring legend by device, pin and bus](legend.md)

[Review G PDF](qet/3040-Review-G.pdf) · [Native QElectroTech master](qet/3040.qet) · [Review instructions](qet/README.md). E07 tracks G. See [power allocations](power.md). The earlier PDF and Draw.io files below remain archived at A.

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

Use the [native QElectroTech project and conventions](qet/README.md) for review G. Freeze the issue A drawings for comparison.

For each revision reconcile drawings and E07 together. Record actual device, terminal, wire ID, cable core, gauge, protection, verification date and reviewer. Preserve redlines separately. No physical commissioning or safety sign-off is implied.
