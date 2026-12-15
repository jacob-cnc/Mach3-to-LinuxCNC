"""Synthetic report tests. The fixture follows the GUI branch's hal_lint examples."""
import unittest

from check_hal_capture import audit_capture
from check_sim_contract import GUI_CONTRACT


def reports():
    pins, signals = [], []
    for name, (kind, direction, endpoints) in GUI_CONTRACT.items():
        inward = direction == "IN"
        pin = "mill-gui." + name
        arrow = "<==" if inward else "==>"
        pins.append(f"mill-gui {kind.lower()} {direction} 0 {pin} {arrow} {name}")
        back = "==>" if inward else "<=="
        links = []
        for end in endpoints.split():
            writer = end.endswith((".out", ".or", ".count", ".tool-change", ".tool-prep-number"))
            peer_dir, peer_arrow, peer_back = ("OUT", "==>", "<==") if writer else ("IN", "<==", "==>")
            pins.append(f"peer {kind.lower()} {peer_dir} 0 {end} {peer_arrow} {name}")
            links.append(f"{peer_back} {end}")
        links = " ".join(links)
        signals.append(f"{kind.lower()} 1 {name} {back} {pin} {links}")
    return "\n".join(pins), "\n".join(signals)


class CaptureTest(unittest.TestCase):
    def test_consistent_but_wrong_peer_directions(self):
        pins, signals = reports()
        for row in pins.splitlines():
            owner, _, direction, _, name, _, signal = row.split()
            if owner != "peer":
                continue
            before, after = ("<==", "==>") if direction == "IN" else ("==>", "<==")
            for wrong, arrow, inverse in (("OUT" if direction == "IN" else "IN", after, before),
                                          ("I/O", "<=>", "<=>")):
                p = pins.replace(f"{direction} 0 {name} {before} {signal}",
                                 f"{wrong} 0 {name} {arrow} {signal}")
                s = signals.replace(f"{after} {name}", f"{inverse} {name}")
                self.assertNotEqual(p, pins)
                self.assertNotEqual(s, signals)
                with self.subTest(name=name, wrong=wrong), self.assertRaisesRegex(ValueError, "peer direction"):
                    audit_capture(p, s)

    def test_cross_report_extra_link(self):
        pins, signals = reports()
        with self.assertRaisesRegex(ValueError, "unexpected peer"):
            audit_capture(pins + "\nother s32 IN 0 extra.pin <== mpg-x", signals)
        with self.assertRaisesRegex(ValueError, "unexpected GUI signal"):
            audit_capture(pins, signals + "\ns32 0 unrelated ==> axis.x.jog-counts")

    def test_all_pins_with_independent_values_and_unrelated_rows(self):
        pins, signals = reports()
        self.assertEqual(audit_capture(pins + "\nother bit IN FALSE other.pin",
                                       signals + "\nbit TRUE other"), 25)

    def test_partial_and_inconsistent_captures(self):
        pins, sigs = reports()
        for p, s, error in [
            (pins.split("\n", 1)[1], sigs, "missing GUI pins"),
            (pins, sigs.split("\n", 1)[1], "missing signals"),
            (pins + "\n" + pins.splitlines()[0], sigs, "duplicate GUI pin"),
            (pins, sigs + "\n" + sigs.splitlines()[0], "duplicate signal"),
            (pins.replace("s32 IN 0 mill-gui.mpg-x", "bit IN 0 mill-gui.mpg-x"), sigs, "type"),
            (pins.replace(" <== mpg-x", ""), sigs, "unlinked"),
            (pins.replace("axis.x.jog-counts", "other.pin"), sigs, "unexpected peer"),
            (pins.replace("axis.x.jog-counts <== mpg-x", "axis.x.jog-counts <== mpg-y"),
             sigs, "inconsistent peer"),
            (pins.replace(" <== mpg-x", " <== mpg-y"), sigs, "unexpected GUI pin"),
            (pins, sigs.replace("==> mill-gui.mpg-x", "<== mill-gui.mpg-x"), "reversed"),
            (pins, sigs.replace("axis.x.jog-counts", "axis.y.jog-counts"), "endpoints"),
            (pins, sigs.replace("==> axis.x.jog-counts", "==> axis.x.jog-counts ==> axis.x.jog-counts"),
             "duplicate endpoint"),
            (pins, sigs + "\nbit FALSE other ==> mill-gui.estop-ok", "unexpected GUI signal"),
        ]:
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                audit_capture(p, s)
