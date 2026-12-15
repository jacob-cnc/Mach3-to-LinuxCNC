# Software interface · A · mock first

## R14 | Manual change review, GUI 5c68fe7

The simulated request, tool number, explicit acknowledgement and request release are suitable for simulation. Do not assign a new physical input. I10 Start and I11 Pause must never acknowledge M6. A spindle command of zero cannot establish physical standstill.

Keep live changes blocked pending independent review of access, spindle coast, axis retention, unexpected restart and the existing stop circuit on E03 and E05. In simulation test held Start, a changed tool number, loss of GUI, abort, E-stop, stale acknowledgement and reconnect. None may complete a new request automatically. Confirm release before another change. Keep probing and measurement disabled until separately qualified.

[Register](hardware/io-register.md) IDs identify logical functions. Use a translation layer in machine/ so GUI code never addresses Mesa pins. This is a proposed contract for Claude's first branch. Do not merge the old board profile.

| Source | Mock representation | Required behavior |
| --- | --- | --- |
| I10 / I11 | Debounced button states | One fresh Start edge after release. Idle requests validation, eligible pause resumes, single block advances once, running ignores. Pause requests hold. Future live HAL owns pause and resume, with no duplicate GUI dispatch. |
| P00–P02 | Signed count per wheel, XYZ order | Preserve each count origin. Rebase on reconnect or re-enable. Reject motion outside eligible manual state. |
| P06 and software mode | Detent ID and Incremental or Velocity | Select physical scale or sensitivity. Apply mode change at rest. No dialogs, no change of physical response on IN/MM. |
| P03–P05 | Feed, spindle and rapid request plus applied value | Indicate invalid or stale selection. Use simulated ranges until approved. |
| I09, I14–I17 | Separate status and validity | Missing, stale or faulted mandatory status blocks commands. Never infer a permissive from absent data. |
| I12 / I13 | Optional device present, selected, active | Both absent is valid for manual operation. No probing when ambiguous or unavailable. |
| M01–M06, S01–S02, O00–O05 | Read-only diagnostics for GUI | No widget drives a raw output. Report commanded and measured quantities separately. |

Each snapshot carries mode, freshness, sequence number, machine state and fault reason. Commands receive a unique request ID and explicit accepted, rejected or timed-out result. Never retry motion on reconnect. Mock is explicitly selected and cannot establish live outputs.

## Panel reconciliation with Claude b077fa6

Use the [panel contract](hardware/panel-bom.md#decode-contract). The mock currently initializes feed at 2/3 travel and spindle at 5/7 for 100%. For proposed center-detent knobs map normalized 0, 0.5, 1 to feed 0%, 100%, 150% and spindle 50%, 100%, 120% in two segments. Update inverse mapping, startup and midpoint tests together. Ranges remain mock-only. Decode one-of-four contacts to logical detents 1–4 before passing to the backend. Keep the coarse jog setting simulation-only pending review.

## First demonstration

- [ ] Start offline in inches. Show a persistent mock banner. Display 0.001 in as 0.0254 mm without changing stored scale or issuing a command.
- [ ] Exercise each wheel, mode and knob position. Confirm no deferred counts after re-enable.
- [ ] Exercise a held Start, pause, single block, stale data and reconnection. Record the mock command log.
- [ ] Show missing probes without blocking manual setup. Keep editor work separate from controller state.
- [ ] Document commands to run tests, limitations and requested interface changes in the Claude branch handoff.

## Machining coolant · Review C

Use [LinuxCNC flood control](https://linuxcnc.org/docs/stable/html/gcode/m-code.html#mcode:m7-m8-m9) for the aquarium-style machining pump. M8 requests flood via iocontrol.0.coolant-flood and M9 clears it. M7 has no assigned actuator. Display requested state separately from proven flow. No flow feedback is installed by this proposal. Manual spindle cooling has no software command or permissive.

| Offline test | Expected observation |
| --- | --- |
| Start up or reconnect with an old request | Output stays off until a fresh request |
| M8 twice, then M9 twice | One on transition and one off transition |
| M7 alone | No O05 demand |
| Tool change with flood requested | No implicit M9 assumption |
| Abort, disable, program end or communication loss | Verify off and no automatic restart before release |
| Every case | O04 stays unused and I15 has no software role |

K3 remains a proposed isolated interface. Confirm pump supply, running and starting load, compatibility with machining fluid, switching device motor rating, branch protection and loss-of-control behavior before enabling hardware. No pump power is drawn from Mesa outputs.
