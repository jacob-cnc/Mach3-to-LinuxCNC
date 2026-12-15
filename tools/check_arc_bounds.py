"""P4.7 offline parser checks. Pass a trusted GUI checkout, never a controller."""
import sys
import unittest
from pathlib import Path


class Sweep(unittest.TestCase):
    def test_interior_limit(self):
        for unit, scale in (("INCHES", 1), ("MM", 25.4)):
            for direction in (-1, 1):
                with self.subTest(unit=unit, direction=direction):
                    # From +X to -X, Y=0 at both ends. Only the interior exceeds travel.
                    log = (f"1 N1 USE_LENGTH_UNITS({unit})\n"
                           f"2 N2 STRAIGHT_TRAVERSE({scale},0,0)\n"
                           f"3 N3 ARC_FEED({-scale},0,0,0,{direction},0)")
                    result = parse_canon(log, ((-2, 2), (-.75, .75), (-1, 1)))
                    self.assertTrue(result.ok and result.complete)
                    self.assertFalse(result.passed)
                    self.assertEqual([(a, n) for a, n, _ in result.limit_problems], [("Y", 3)])
                    self.assertAlmostEqual(result.extents.lo[1], min(0, direction))
                    self.assertAlmostEqual(result.extents.hi[1], max(0, direction))
                    self.assertTrue(parse_canon(log, ((-2, 2), (-1, 1), (-1, 1))).passed)

    def test_full_circle_with_work_offset(self):
        log = ("1 N1 USE_LENGTH_UNITS(INCHES)\n2 N2 SET_G5X_OFFSET(1,2,3,0)\n"
               "3 N3 STRAIGHT_TRAVERSE(1,0,0)\n4 N4 ARC_FEED(1,0,0,0,1,0)")
        result = parse_canon(log, ((0, 4), (1, 3.5), (-1, 1)))
        self.assertFalse(result.passed)
        self.assertEqual(result.limit_problems[0][:2], ("Y", 4))
        self.assertEqual(list(result.extents.lo), [1, 2, 0])
        self.assertEqual(list(result.extents.hi), [3, 4, 0])

    def test_non_xy_incomplete(self):
        for plane in ("XZ", "YZ"):
            log = (f"1 N1 SELECT_PLANE({plane})\n2 N2 STRAIGHT_TRAVERSE(1,0,0)\n"
                   "3 N3 ARC_FEED(-1,0,0,0,1,0)")
            result = parse_canon(log)
            self.assertFalse(result.complete)
            self.assertFalse(result.passed)

    def test_unknown_xy_start(self):
        source = "G20 G17 G90 G94 G54 G91.1\nG0 Z0\nG3 X-1 Y0 I-1 J0 F10\nM2"
        result = scan(source)
        self.assertFalse(result.ok)
        self.assertEqual(result.line, 3)
        self.assertIn("arc start", result.reason)

    def test_source_filter(self):
        prefix = "G20 G17 G90 G94 G54 G91.1\nG0 X1 Y0 Z0\n"
        self.assertTrue(scan(prefix + "G3 X-1 Y0 I-1 J0 F10\nM2").ok)
        for block in ("G3 X-1 Y0 R1 F10", "G3 X-1 Y0 I-1 J0 Z-1 F10",
                      "G3 X-1 Y0 I-1 J0 P2 F10", "G18 G2 X-1 Z0 I-1 K0 F10"):
            with self.subTest(block=block):
                result = scan(prefix + block + "\nM2")
                self.assertFalse(result.ok)
                self.assertEqual(result.line, 3)


if __name__ == "__main__":
    if len(sys.argv) != 2 or not (Path(sys.argv[1]) / "machine/program_check.py").is_file():
        sys.exit("Usage: python tools/check_arc_bounds.py GUI_ROOT")
    sys.path.insert(0, str(Path(sys.argv.pop()).resolve()))
    from machine.program_check import parse_canon
    from machine.program_subset import scan
    unittest.main()
