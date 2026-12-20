# Root cause: the 8 tool-setter SIM failures on the mill PC — 2026-12-18

Investigated on the mill PC against `claude/mill-gui-foundation` `badd115`, in the
LinuxCNC **simulation** only. No Mesa hardware, no motion on the real machine.

## One cause behind all eight

`machine/live_backend.py:1045`

~~~python
z_top = self._ini.limits[2][1] if len(self._ini.limits) > 2 else 0.0
line = tool_call_line(cfg, settings, units, z_top)
~~~

`self._ini.limits[2][1]` is the Z **upper soft limit** itself. It is passed as the
setter cycle's "Z top", and `mill_probe_tool.ngc` opens with `G53 G0 Z#3`. So the
first move of the cycle is commanded to **exactly the Z maximum soft limit, with no
margin**. LinuxCNC's motion rejects it:

~~~
Exceeded POSITIVE soft limit (0.00010) on joint 2
Joint must be unhomed, jogged into limits, rehomed
~~~

The probe never starts. Every tool-setter test then fails on this first move, long
before reaching the behaviour it was written to check, which is why all six
`test_setter_contact_fault` variants plus `test_33` and `test_37` fail the same way.

In `config/sim/industry-mill-sim.ini` the Z limits are `MIN_LIMIT = -3.0`,
`MAX_LIMIT = 0.0001`, and the INI already carries this comment:

~~~
# 0.0001 above HOME: a move to machine Z0 through a G21 tool offset can round
~~~

So the margin was raised once already to absorb rounding on moves to Z0 — and then
the GUI took the new limit as its commanded top, recreating zero margin at the new
boundary.

The GUI's own precheck accepts it, `machine/probing.py:344`:

~~~python
if not z0 <= top <= z1:
    return "the commanded Z top is outside Z travel"
~~~

`top == z1` passes, so the cycle is ACCEPTED and then fails inside the controller.
The precheck even loops over `k in (None, 1.0, 25.4)` to model unit rounding, but
only for the check — never for the value actually sent.

## Proof

Same cycle, same machine, one line changed in the subroutine
(`G53 G0 Z#3` → `G53 G0 Z[#3 - 0.0005]`):

| | result |
| --- | --- |
| as shipped | `ok=False`, `Exceeded POSITIVE soft limit (0.00010) on joint 2`, Z never leaves the top |
| 0.0005 in of margin | `ok=True`, trip at machine Z **-2.2500550**, both touches, `mill_second_touch_ok` |

The simulated setter was at `-2.25` in both runs. Nothing else differed.

## Two theories tested and discarded

Recorded so nobody re-runs them.

* **`SETTER_ZERO_Z = -3.5` is below `MIN_LIMIT = -3.0`.** True, and it looks damning,
  but that value is only used to turn a trip into a length (`probing.py:365`); it is
  never a move target.
* **The tool length offset pushes the move past the limit.** `T1` carries `Z+1.0`
  and the sim setter watches `joint.2.pos-fb` (the gauge line), so this was the
  natural suspect. Cancelling the offset with `G49` first changes nothing — the
  failure is identical. The offset does shift the probe (a `G38.3` to WCS `-2.5999`
  leaves the gauge line at `-1.5999`), but that is not what breaks the cycle.

## Suggested fix — GUI thread's call

Command a top **below** the limit rather than on it. The margin belongs where the
value is produced, `live_backend.py:1045`, so every caller gets it; and
`probing.py:344` should reject a top that is not strictly inside travel, so the
precheck stops accepting a move the controller will refuse.

## Second, separate defect: the operator sees the wrong line

The controller sends two messages. `ProbeResult.error` carries only
`Joint must be unhomed, jogged into limits, rehomed` — the explanatory line — while
`Exceeded POSITIVE soft limit (0.00010) on joint 2`, the line naming the axis and the
value, is dropped. In `live_backend.py:561`:

~~~python
self._probe_run.setdefault("controller_error", msgs[-1])
~~~

Both lines do reach `MachineSnapshot.messages`, so nothing is lost at the backend;
only the probe result is impoverished. On the machine this would send an operator
hunting a homing fault that does not exist. Worth fixing with the cause above.

## Not investigated

The ninth SIM failure, `tests/sim/test_program_check_rs274.py::test_work_zero_too_high_is_caught_on_the_retract_line`,
is unrelated to probing and was not looked at.
