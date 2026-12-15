import tempfile
import unittest
from pathlib import Path
from check_sim_contract import audit

INI = """[MILL_GUI]
PROFILE = sim
[TRAJ]
LINEAR_UNITS = inch
[HAL]
HALFILE = base.hal
POSTGUI_HALFILE = extra/panel.hal
SHUTDOWN = stop.hal
"""
BASE = """loadrt trivkins
loadrt motmod
net probe-input => motion.probe-input
"""
PANEL = """net cycle-start => debounce.0.0.in
net cycle-pause => debounce.0.1.in
"""


class SimContract(unittest.TestCase):
    def test_mutations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "extra").mkdir()
            files = {"industry-mill-sim.ini": INI, "base.hal": BASE,
                     "extra/panel.hal": PANEL, "stop.hal": "# manual coolant only"}
            for path, data in files.items():
                (root / path).write_text(data)
            self.assertEqual(audit(root), (2, 3))
            for path, data, reason in [
                ("industry-mill-sim.ini", INI.replace("= sim", "= sim\nPROFILE = live"), "PROFILE"),
                ("industry-mill-sim.ini", INI.replace("inch", "mm"), "LINEAR_UNITS"),
                ("industry-mill-sim.ini", INI.replace("stop.hal", "../stop.hal"), "path"),
                ("extra/panel.hal", PANEL + "loadrt hm2_eth", "module"),
                ("extra/panel.hal", PANEL.replace("cycle-start", "cycle-pause"), "misassigned"),
                ("extra/panel.hal", PANEL + "net other motion.probe-input", "duplicate"),
                ("stop.hal", "net flood iocontrol.0.coolant-flood", "manual coolant"),
                ("stop.hal", "source other.hal", "command"),
            ]:
                with self.subTest(reason=reason):
                    (root / path).write_text(data)
                    with self.assertRaisesRegex(ValueError, reason):
                        audit(root)
                    (root / path).write_text(files[path])
