"""Panel decode contract (docs/hardware/panel-bom.md, Codex B)."""

import pytest

from machine.panel_decode import (
    FEED_RANGE, SPINDLE_RANGE, PotCalibration, SelectorDecoder, code_contacts,
    contacts_code, fraction_to_norm, override_fraction, selector_state,
)


@pytest.mark.parametrize("norm,feed,spindle", [
    (0.0, 0.0, 0.5), (0.5, 1.0, 1.0), (1.0, 1.5, 1.2), (0.25, 0.5, 0.75), (0.75, 1.25, 1.1)])
def test_two_segment_mapping_has_100_at_center(norm, feed, spindle):
    assert override_fraction(norm, FEED_RANGE) == pytest.approx(feed)
    assert override_fraction(norm, SPINDLE_RANGE) == pytest.approx(spindle)


def test_center_deadband_snaps_to_exactly_100():
    assert override_fraction(0.51, FEED_RANGE) == 1.0
    assert override_fraction(0.49, SPINDLE_RANGE) == 1.0


@pytest.mark.parametrize("frac", [0.0, 0.3, 1.0, 1.4, 1.5])
def test_inverse_mapping(frac):
    assert override_fraction(fraction_to_norm(frac, FEED_RANGE), FEED_RANGE) == pytest.approx(frac)


def test_calibration_uses_measured_center_and_rejects_out_of_range():
    cal = PotCalibration(low=0.05, center=1.80, high=3.25)    # off-center detent
    assert cal.normalize(1.80) == 0.5
    assert cal.normalize(0.05) == 0.0 and cal.normalize(3.25) == 1.0
    assert cal.normalize(None) is None
    assert cal.normalize(3.6) is None and cal.normalize(-0.5) is None


def test_contacts():
    assert contacts_code((False, True, False, False)) == 2
    assert contacts_code((False,) * 4) is None
    assert contacts_code((True, True, False, False)) is None
    assert code_contacts(3) == (False, False, True, False, False, False)   # 1P6T
    assert code_contacts(None) == (False,) * 6
    assert contacts_code(code_contacts(6)) == 6


@pytest.mark.parametrize("throw,state,code", [
    (1, "ok", 1), (2, "ok", 2), (3, "ok", 3), (4, "ok", 4),
    (5, "reserved", None), (6, "reserved", None), (None, "invalid", None)])
def test_six_individual_states(throw, state, code):
    """Review C: test each of six throws plus no contact."""
    d = SelectorDecoder(settle_s=0.25)
    d.update(code_contacts(throw), 0.0)
    assert d.update(code_contacts(throw), 0.3) == code
    assert d.state == state
    assert d.raw_code == throw
    assert selector_state(throw) == state


def test_reserved_throw_never_holds_a_code_and_recovers():
    d = SelectorDecoder(settle_s=0.25)
    d.update(code_contacts(4), 0.0)
    assert d.update(code_contacts(4), 0.3) == 4
    assert d.update(code_contacts(None), 0.32) == 4 and d.state == "settling"
    assert d.update(code_contacts(5), 0.35) == 4                 # passing through
    assert d.update(code_contacts(5), 0.65) is None and d.state == "reserved"
    # Overlapping 5 and 6 is invalid, not "reserved".
    both = (False,) * 4 + (True, True)
    d.update(both, 0.7)
    assert d.update(both, 1.0) is None and d.state == "invalid"
    d.update(code_contacts(1), 1.1)
    assert d.update(code_contacts(1), 1.4) == 1 and d.state == "ok"   # recovery
    assert selector_state(0) == "invalid" and selector_state(7) == "invalid"


def test_selector_holds_during_transition_then_flags_invalid():
    d = SelectorDecoder(settle_s=0.25)
    assert d.update(code_contacts(1), 0.0) is None          # not yet stable
    assert d.update(code_contacts(1), 0.3) == 1 and d.state == "ok"
    assert d.update((False,) * 4, 0.35) == 1 and d.state == "settling"
    assert d.update(code_contacts(2), 0.40) == 1            # new throw not yet stable
    assert d.update(code_contacts(2), 0.70) == 2
    d.update((True, True, False, False), 0.8)
    assert d.update((True, True, False, False), 1.1) is None and d.state == "invalid"
