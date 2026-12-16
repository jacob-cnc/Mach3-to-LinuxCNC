"""Synthetic report tests. The fixture follows the GUI branch's hal_lint examples."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from check_hal_capture import audit_capture, audit_pair
from check_sim_contract import GUI_CONTRACT, panel_contract


def reports(contract=GUI_CONTRACT):
    pins, signals = [], []
    for name, (kind, direction, endpoints) in contract.items():
        inward = direction == "IN"
        pin = "mill-gui." + name
        arrow = "<==" if inward else "==>"
        pins.append(f"mill-gui {kind.lower()} {direction} 0 {pin} {arrow} {name}")
        back = "==>" if inward else "<=="
        links = []
        for end in endpoints.split():
            writer = end.endswith((".out", ".or", ".count", ".tool-change", ".tool-prep-number"))
            peer_dir, peer_arrow, peer_back = ("OUT", "==>", "<==") if writer else ("IN", "<==", "==>")
            if end == "tc-ack-latch.out":
                peer_dir, peer_arrow, peer_back = "I/O", "<=>", "<=>"
            pins.append(f"peer {kind.lower()} {peer_dir} 0 {end} {peer_arrow} {name}")
            links.append(f"{peer_back} {end}")
        links = " ".join(links)
        signals.append(f"{kind.lower()} 1 {name} {back} {pin} {links}")
    return "\n".join(pins), "\n".join(signals)


class CaptureTest(unittest.TestCase):
    def test_wheel_recovery_endpoints(self):
        contract = panel_contract(iter(["wheel-ready.out"]))
        self.assertEqual(audit_capture(*reports(contract)), len(GUI_CONTRACT) + 2)
        for missing in ("wheel-data-valid", "wheel-data-stable"):
            partial = dict(contract)
            del partial[missing]
            with self.assertRaises(ValueError):
                audit_capture(*reports(partial))

    def test_start_recovery_endpoints(self):
        contract = panel_contract(["start-up.in", "start-link.in0"])
        self.assertEqual(audit_capture(*reports(contract)), len(GUI_CONTRACT))
        for missing in ("cycle-start", "estop-ok-valid"):
            partial = dict(contract)
            partial[missing] = GUI_CONTRACT[missing]
            with self.assertRaisesRegex(ValueError, "endpoints"):
                audit_capture(*reports(partial))

    def test_capture_metadata(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            meta = {}
            stamp = "2026-12-15T12:01:00+00:00"
            for name, report in zip(("pins.txt", "signals.txt"), reports()):
                data = report.encode()
                (root / name).write_bytes(data)
                meta[name] = dict(start=stamp, finish=stamp, sha256=sha256(data).hexdigest())
            manifest = root / "pair.json"
            with self.assertRaises(FileNotFoundError):
                audit_pair(root)
            manifest.write_text(json.dumps(meta))
            self.assertEqual(audit_pair(root), 25)
            for duplicate in ('"pins.txt": {}, ', '"sha256": "wrong", ', '"start": null, '):
                key = duplicate.split(":")[0]
                manifest.write_text(json.dumps(meta).replace(key, duplicate + key, 1))
                with self.assertRaisesRegex(ValueError, "duplicate"):
                    audit_pair(root)
            for wrong in (None, stamp[:-6], "2026-12-14T12:00:00+00:00"):
                meta["pins.txt"]["start"] = wrong
                manifest.write_text(json.dumps(meta))
                with self.assertRaises(ValueError):
                    audit_pair(root)
            meta["pins.txt"]["start"] = stamp
            manifest.write_text(json.dumps(meta))
            (root / "pins.txt").write_bytes(reports()[0].replace(" IN 0 ", " IN 1 ").encode())
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                audit_pair(root)

    def test_consistent_but_wrong_peer_directions(self):
        pins, signals = reports()
        for row in pins.splitlines():
            owner, _, direction, _, name, _, signal = row.split()
            if owner != "peer":
                continue
            arrows = {"IN": ("<==", "==>"), "OUT": ("==>", "<=="), "I/O": ("<=>", "<=>")}
            before, after = arrows[direction]
            for wrong, (arrow, inverse) in arrows.items():
                if wrong == direction:
                    continue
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
