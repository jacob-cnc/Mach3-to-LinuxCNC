"""A missing fault description must never grant motion permission."""
from dataclasses import replace

import pytest

from machine.cycle import ProgramState
from machine.interface import manual_block_reason, motion_block_reason, touch_off_block_reason
from tests.conftest import ready


@pytest.mark.parametrize("reason", ["", "drive fault"])
def test_fault_state_blocks_even_without_text(mock, clock, reason):
    idle = ready(mock, clock)
    fault = replace(idle, program_state=ProgramState.FAULTED, fault_reason=reason)
    for guard in (motion_block_reason, manual_block_reason, touch_off_block_reason):
        assert not guard(idle)
        assert guard(fault) == (reason or "program fault")
