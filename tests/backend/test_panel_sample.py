"""A pin can change between two reads in a single poll."""
from collections import Counter

from machine.interface import OperatingMode
from machine.live_backend import LiveBackend
from tests.backend.test_live_backend import FakeComp, fake_linuxcnc, write_ini


class ChangingPanel(FakeComp):
    def __init__(self):
        super().__init__({
            "feed-override": (0.0, 0.75), "spindle-override": (None, 1.0),
            "wheel-data-valid": (True, True), "wheel-data-stable": (True, True),
            "mpg-x": (-1, 3), "mpg-y": (0, 1), "mpg-z": (None, 4),
            "cycle-start": (False, True), "cycle-pause": (True, False),
            "jog-select": (1, 2), "rapid-select": (2, 1), "jog-enable": (True, False),
        })
        self.reads = Counter()

    def __getitem__(self, name):
        values = super().__getitem__(name)
        index = self.reads[name]
        self.reads[name] += 1
        value = values[index % 2]
        if value is None:
            raise RuntimeError("transient read failure")
        return value


def test_panel_and_pin_table_share_one_read(tmp_path):
    module, _, _ = fake_linuxcnc(write_ini(tmp_path, "sim"))
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=module)
    comp = ChangingPanel()
    backend._comp = comp
    backend._bound = set(comp)
    for i in range(2):
        snap = backend.poll()
        assert snap.connected
        raw = {p.name: p.value for p in snap.hal_pins}
        p = snap.panel
        assert p.feed.requested == raw["feed-override"] == (0.0, 0.75)[i]
        assert p.feed.valid
        assert p.spindle.requested == raw["spindle-override"] == (None, 1.0)[i]
        assert p.spindle.valid == bool(i)
        assert p.wheel_counts == ((-1, 0, 0), (3, 1, 4))[i]
        assert raw["mpg-z"] == (None, 4)[i]
        assert p.start_pressed == raw["cycle-start"]
        assert p.pause_pressed == raw["cycle-pause"]
        assert p.knob_detent == raw["jog-select"]
        assert p.rapid_code == raw["rapid-select"]
        assert bool(p.jog_block_reason) != raw["jog-enable"]
        assert comp.reads == {name: i + 1 for name in comp}


def test_unbound_raw_value_is_never_a_request(tmp_path):
    module, _, _ = fake_linuxcnc(write_ini(tmp_path, "sim"))
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=module)
    backend._comp = FakeComp({"feed-override": 0.0, "cycle-start": True})
    backend._bound = set()
    snap = backend.poll()
    assert snap.connected and not snap.panel.connected
    assert snap.panel.feed.requested is None and not snap.panel.feed.valid
    assert not snap.panel.start_pressed


def test_cabinet_only_then_partial_panel_recovery(tmp_path):
    module, _, _ = fake_linuxcnc(write_ini(tmp_path, "sim"))
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=module)
    backend._comp = FakeComp({"cycle-pause": True, "jog-enable": True, "mpg-x": 0})
    backend._bound = {"cycle-pause", "jog-enable"}
    panel = backend.poll().panel
    assert panel.pause_pressed and not panel.connected
    backend._comp.update({"wheel-data-valid": True, "wheel-data-stable": True})
    backend._bound.update(("mpg-x", "wheel-data-valid", "wheel-data-stable"))
    panel = backend.poll().panel
    assert panel.connected and panel.wheel_counts[0] == 0
    backend._bound.remove("mpg-x")
    assert not backend.poll().panel.connected
