from itertools import product
import pytest
from machine.panel_decode import SelectorDecoder


def test_all_selector_masks_and_recovery():
    for bits in product((False, True), repeat=6):
        d = SelectorDecoder()
        d.update(bits, 0)
        result = d.update(bits, 1)
        throw = bits.index(True) + 1 if sum(bits) == 1 else None
        assert result == (throw if throw in (1, 2, 3, 4) else None)
        assert d.state == ("invalid" if throw is None else "reserved" if throw > 4 else "ok")
        valid = (False, True, False, False, False, False)
        d.update(valid, 2)
        assert d.update(valid, 3) == 2


@pytest.mark.parametrize("name", ["feed", "spindle"])
@pytest.mark.parametrize("raw", [float("nan"), float("inf"), -float("inf")])
def test_bad_analog_sample(mock, clock, name, raw):
    mock.poll()
    clock.advance(1)
    previous = getattr(mock.poll().panel, name).applied
    mock.panel_set_pot_volts(name, raw)
    clock.advance(0.1)
    out = getattr(mock.poll().panel, name)
    assert not out.valid and out.applied == previous
    mock.panel_set_pot_volts(name, 1.65)
    clock.advance(0.1)
    assert getattr(mock.poll().panel, name).valid


@pytest.mark.parametrize("contacts", [(False, False, False, True), (True,) + (False,) * 6])
def test_wrong_width(mock, clock, contacts):
    mock.panel_set_rapid(2)
    mock.poll()
    clock.advance(1)
    assert mock.poll().panel.rapid.applied == 0.25
    mock.panel_set_rapid_contacts(contacts)
    mock.panel_set_knob_contacts(contacts)
    mock.poll()
    clock.advance(1)
    p = mock.poll().panel
    assert p.rapid_state == p.knob_state == "invalid"
    assert p.rapid.applied == 0.25 and p.knob_detent is None
