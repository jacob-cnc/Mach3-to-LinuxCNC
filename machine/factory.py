"""Explicit backend selection. There is no automatic choice and no fallback.

The donor smart launcher picked live or mock depending on whether linuxcnc
imported. That is replaced here (PROJECT_PLAN "Industry CAM reuse contract"):
the operator chooses offline, sim or live at launch, and a failed SIM/LIVE
attach yields a disconnected, command-locked backend - never the mock.
"""

from __future__ import annotations

from machine.interface import MachineBackend, OperatingMode


def create_backend(mode: OperatingMode | str) -> MachineBackend:
    mode = OperatingMode(mode) if isinstance(mode, str) else mode
    if mode is OperatingMode.OFFLINE:
        from machine.mock_backend import MockBackend
        return MockBackend(positive_home=True)
    from machine.live_backend import LiveBackend
    return LiveBackend(mode)
