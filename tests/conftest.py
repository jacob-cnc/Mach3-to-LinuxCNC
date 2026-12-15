import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_FONT_DPI", "96")          # lathe screen: 1920x1080 at 96 DPI

import pytest  # noqa: E402


class FakeClock:
    def __init__(self, t: float = 1000.0) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t

    def advance(self, dt: float) -> None:
        self.t += dt


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def mock(clock):
    from machine.mock_backend import MockBackend
    return MockBackend(clock=clock)


def run(backend, clock, seconds: float, step: float = 0.02):
    """Advance simulated time, polling like the GUI timer."""
    n = max(1, int(round(seconds / step)))
    for _ in range(n):
        clock.advance(step)
        backend.poll()
    return backend.snapshot


def ready(backend, clock, home: bool = True):
    """E-stop reset, machine on and (optionally) homed."""
    assert backend.estop_reset().ok
    assert backend.machine_on().ok
    run(backend, clock, 0.1)
    if home:
        assert backend.home_all().ok
        run(backend, clock, 1.2)
        assert backend.snapshot.all_homed
    return backend.snapshot
