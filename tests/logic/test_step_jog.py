"""Step jog: one literal machine-coordinate move, inside the soft limits."""

from dataclasses import replace

from gui.manual.step_jog import step_line
from machine.cycle import ProgramState
from machine.interface import (AxisState, Freshness, MachineSnapshot, OperatingMode,
                               PowerState, StatusInput)

OK = StatusInput(True, True, True)

LIMITS = ((0.0, 15.5), (0.0, 11.5), (-3.0, 0.0))


def snap(**kw):
    s = MachineSnapshot(mode=OperatingMode.SIM, connected=True, freshness=Freshness.FRESH,
                        power=PowerState.ON, program_state=ProgramState.IDLE,
                        statuses={"I09": OK, "I14": OK},
                        axes=(AxisState(machine_in=5.0, homed=True),
                              AxisState(machine_in=5.0, homed=True),
                              AxisState(machine_in=-0.005, homed=True)))
    return replace(s, **kw)


def test_step_is_machine_coordinates_in_interpreter_units():
    line, why = step_line(snap(), 0, 0.01, LIMITS)
    assert why == "" and line == "G53 G1 X5.0100 F20"
    line, _ = step_line(snap(program_units="G21"), 0, 0.01, LIMITS)
    assert line == "G53 G1 X127.2540 F508"


def test_refused_outside_limits_while_moving_or_unhomed():
    assert "soft limits" in step_line(snap(), 2, 0.01, LIMITS)[1]
    moving = snap(axes=(AxisState(machine_in=5.0, homed=True, moving=True),) * 3)
    assert step_line(moving, 0, 0.01, LIMITS)[1]
    assert "homed" in step_line(snap(axes=(AxisState(),) * 3), 0, 0.01, LIMITS)[1]
    assert step_line(snap(), 0, 0.01, ())[1]
