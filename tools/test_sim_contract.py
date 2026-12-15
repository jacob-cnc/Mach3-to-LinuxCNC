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
loadrt select8 names=probe-sel
"""
PANEL = """net cycle-start => debounce.0.0.in
net cycle-pause => debounce.0.1.in
net probe-select => probe-sel.sel
net probe-sel-none probe-sel.out0 => probe-sel-ok-a.in0
net probe-sel-work probe-sel.out1 => probe-work-sel.in0 probe-sel-ok-a.in1 probe-wrong-a.in0
net probe-sel-tool probe-sel.out2 => probe-tool-sel.in0 probe-sel-ok-b.in1 probe-wrong-b.in0
net probe-work => probe-work-sel.in1 probe-wrong-b.in1
net probe-tool => probe-tool-sel.in1 probe-wrong-a.in1
net probe-work-selected probe-work-sel.out => probe-any.in0
net probe-tool-selected probe-tool-sel.out => probe-any.in1
net probe-input probe-any.out => motion.probe-input motion.digital-in-00
net probe-sel-ok-1 probe-sel-ok-a.out => probe-sel-ok-b.in0
net probe-sel-valid probe-sel-ok-b.out => probe-sel-invalid.in
net probe-wrong-work probe-wrong-a.out => probe-wrong.in0
net probe-wrong-tool probe-wrong-b.out => probe-wrong.in1
net probe-wrong-device probe-wrong.out => probe-fault-or.in0
net probe-sel-bad probe-sel-invalid.out => probe-fault-or.in1
net probe-fault probe-fault-or.out => halui.abort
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
            self.assertEqual(audit(root), (3, 38))
            for path, data, reason in [
                ("industry-mill-sim.ini", INI.replace("= sim", "= sim\nPROFILE = live"), "PROFILE"),
                ("industry-mill-sim.ini", INI.replace("inch", "mm"), "LINEAR_UNITS"),
                ("industry-mill-sim.ini", INI.replace("stop.hal", "../stop.hal"), "path"),
                ("extra/panel.hal", PANEL + "loadrt hm2_eth", "module"),
                ("extra/panel.hal", PANEL.replace("cycle-start", "cycle-pause"), "misassigned"),
                ("extra/panel.hal", PANEL + "net other motion.probe-input", "duplicate"),
                ("base.hal", BASE.replace("loadrt select8 names=probe-sel", ""), "selector"),
                ("extra/panel.hal", PANEL.replace("probe-sel.out1", "probe-sel.out4"), "misassigned"),
                ("extra/panel.hal", PANEL.replace("probe-work =>", "probe-tool =>"), "misassigned"),
                ("extra/panel.hal", PANEL.replace("halui.abort", "unused"), "misassigned"),
                ("extra/panel.hal", PANEL.replace("probe-wrong-b.in1", "unused"), "misassigned"),
                ("extra/panel.hal", PANEL.replace("motion.digital-in-00", "motion.digital-in-01"), "misassigned"),
                ("extra/panel.hal", PANEL + "net other motion.digital-in-00", "duplicate"),
                ("stop.hal", "net flood iocontrol.0.coolant-flood", "manual coolant"),
                ("stop.hal", "source other.hal", "command"),
            ]:
                with self.subTest(reason=reason):
                    (root / path).write_text(data)
                    with self.assertRaisesRegex(ValueError, reason):
                        audit(root)
                    (root / path).write_text(files[path])

class GuiContract(unittest.TestCase):
    def test_declarations_and_signal_endpoints(self):
        from check_sim_contract import GUI_CONTRACT, check_gui
        rows = [(name, typ, direction) for name, (typ, direction, _) in GUI_CONTRACT.items()]
        pins = {pin: name for name, (_, _, group) in GUI_CONTRACT.items()
                for pin in group.split()}

        def source(items):
            return "raise RuntimeError('must never execute')\nGUI_PINS = " + repr(items)

        self.assertEqual(len(rows), 25)
        check_gui(source(rows[::-1]), pins)
        for bad, reason in [
            (rows + rows[:1], "duplicate"),
            (rows[:-1], "missing"),
            (rows + [("unknown", "BIT", "OUT")], "unexpected"),
            ([("mpg-x", "BIT", "IN") if r[0] == "mpg-x" else r for r in rows], "type"),
            ([("tool-changed", "BIT", "IN") if r[0] == "tool-changed" else r for r in rows],
             "direction"),
        ]:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                check_gui(source(bad), pins)
        with self.assertRaisesRegex(ValueError, "one literal"):
            check_gui(source(rows) + "\nGUI_PINS = ()", pins)
        for bad in [
            {**pins, "axis.x.jog-counts": "mpg-y", "axis.y.jog-counts": "mpg-x"},
            {**pins, "unreviewed.in": "cycle-start"},
            {k: v for k, v in pins.items() if k != "axis.z.jog-enable"},
        ]:
            with self.assertRaisesRegex(ValueError, "endpoints"):
                check_gui(source(rows), bad)
