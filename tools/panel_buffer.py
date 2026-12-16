"""Offline R14 timing model. No HAL connections. Inputs are synthetic or captured."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Transfer:
    tick: int
    board_fresh: bool
    running_at_read: bool
    running_after_write: bool
    faults_after_write: int
    counts: tuple[int, int, int]


class WheelBuffer:
    """Stage at read, qualify after write, present the prior frame next tick."""

    def __init__(self):
        self.pending = None
        self.last_tick = None

    def step(self, frame: Transfer):
        previous, self.pending = self.pending, None
        contiguous = self.last_tick is not None and frame.tick == self.last_tick + 1
        if self.last_tick is not None and frame.tick <= self.last_tick:
            return None
        self.last_tick = frame.tick
        if not (frame.board_fresh and frame.running_at_read):
            return None
        if frame.running_after_write and frame.faults_after_write == 0:
            self.pending = frame.counts
        # The prior frame is all the consumer can know before this tick's write.
        return previous if contiguous else None
