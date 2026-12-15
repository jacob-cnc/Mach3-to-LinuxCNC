import pytest

from machine.jog import JogController, JogMode, WheelChannel, per_count_travel_in


def test_channel_first_take_only_rebases():
    ch = WheelChannel()
    assert ch.take(500) == 0
    assert ch.take(503) == 3
    assert ch.take(501) == -2


def test_channel_wraps_8bit():
    ch = WheelChannel(modulus=256)
    ch.rebase(250)
    assert ch.take(4) == 10       # 250 -> 255 -> 0 -> 4
    assert ch.take(250) == -10


def test_incremental_scale_per_detent():
    j = JogController()
    j.process((0, 0, 0), 2, eligible=True)          # enable, rebase
    reqs = j.process((5, 0, -3), 2, eligible=True)
    assert [(r.axis, r.distance_in) for r in reqs] == [(0, pytest.approx(0.005)),
                                                       (2, pytest.approx(-0.003))]


def test_counts_while_ineligible_are_discarded():
    j = JogController()
    j.process((0, 0, 0), 3, eligible=True)
    assert j.process((100, 0, 0), 3, eligible=False, reason="machine off") == []
    assert j.last_reject_reason == "machine off"
    # Re-enable: first cycle only rebases, nothing deferred.
    assert j.process((100, 0, 0), 3, eligible=True) == []
    reqs = j.process((101, 0, 0), 3, eligible=True)
    assert len(reqs) == 1 and reqs[0].distance_in == pytest.approx(0.01)


def test_invalid_knob_blocks_and_discards():
    j = JogController()
    j.process((0, 0, 0), 2, eligible=True)
    assert j.process((10, 0, 0), None, eligible=True) == []
    assert "knob" in j.last_reject_reason
    assert j.process((10, 0, 0), 2, eligible=True) == []   # not replayed


def test_mode_change_pending_until_rest():
    j = JogController()
    assert not j.request_mode(JogMode.VELOCITY, at_rest=False)
    assert j.mode is JogMode.INCREMENTAL and j.pending_mode is JogMode.VELOCITY
    assert not j.apply_pending_if_rest(at_rest=False)
    assert j.apply_pending_if_rest(at_rest=True)
    assert j.mode is JogMode.VELOCITY and j.pending_mode is None


def test_mode_changes_scale_not_knob():
    assert per_count_travel_in(4, JogMode.INCREMENTAL) == 0.1
    assert per_count_travel_in(4, JogMode.VELOCITY) == 0.04
    assert per_count_travel_in(None, JogMode.VELOCITY) is None
