"""P4.4 offline acceptance. Run only against a trusted GUI checkout."""
import sys
import unittest
from pathlib import Path

if __name__ != "__main__":
    raise ImportError("Run this fixture directly with the GUI root as its argument")
if len(sys.argv) != 2 or not (Path(sys.argv[1]) / "gui/unit_state.py").is_file():
    sys.exit("Usage: python tools/check_display_units.py GUI_ROOT")
sys.path.insert(0, str(Path(sys.argv.pop()).resolve()))
from gui.unit_state import UnitState
from machine.gcode_sim import read_program
from machine.units import DisplayUnits

IN, MM = DisplayUnits.INCH, DisplayUnits.MM


class DisplayContract(unittest.TestCase):
    def test_program_display_matrix(self):
        for source in ("G20 G90\nG1 X1 Y-0.5 F10", "G21 G90\nG1 X25.4 Y-12.7 F254"):
            for mode, factor, feed in [(IN, 1, "10.0 in/min"), (MM, 25.4, "254 mm/min")]:
                with self.subTest(source=source, mode=mode):
                    ui = UnitState(mode)
                    move = read_program(source)[1].moves[0]
                    self.assertAlmostEqual(ui.to_display(move.end[0]), factor)
                    self.assertAlmostEqual(ui.to_display(move.end[1]), -factor / 2)
                    self.assertEqual(ui.feed(move.feed_in_min), feed)
                    self.assertAlmostEqual(move.feed_in_min, 10)

    def test_mixed_blocks(self):
        blocks = read_program("G20 G90\nG1 X1 F10\nG21 G1 X-12.7 F254\nG20 G1 X0.25 F10")
        for block, expected in zip(blocks[1:], (1, -0.5, 0.25), strict=True):
            self.assertAlmostEqual(block.moves[0].end[0], expected)
            self.assertAlmostEqual(block.moves[0].feed_in_min, 10)

    def test_edit_order_and_increment(self):
        ui = UnitState()
        events = []
        ui.about_to_change.connect(lambda new: events.append(("before", ui.units, new)))
        ui.changed.connect(lambda new: events.append(("after", ui.units, new)))
        ui.set_units(IN)
        self.assertFalse(events)
        for _ in range(100):
            ui.toggle()
            self.assertEqual(ui.increment(0.0001), "0.00254 mm")
            self.assertAlmostEqual(ui.from_display(-12.7), -0.5)
            ui.toggle()
            self.assertEqual(ui.increment(0.0001), "0.0001 in")
        self.assertEqual(events, [("before", IN, MM), ("after", MM, MM),
                                  ("before", MM, IN), ("after", IN, IN)] * 100)
        ui.toggle()
        self.assertEqual(UnitState().units, IN)


unittest.main()
