"""Use a separate SIM session so no module-scoped GUI owns mill-gui."""
import os

import pytest

from machine.interface import OperatingMode
from machine.live_backend import LiveBackend
from tests.sim.test_sim_integration import sim  # noqa: F401


@pytest.mark.skipif(os.environ.get("MILL_SIM_WINDOW_RECOVERY") != "1",
                    reason="optional Qt SIM display recovery")
def test_sim_window_recovery(sim, qapp, monkeypatch, tmp_path):
    from tests.window_recovery import check_recovery

    check_recovery(lambda: LiveBackend(OperatingMode.SIM), monkeypatch, tmp_path, require_hal=True)
