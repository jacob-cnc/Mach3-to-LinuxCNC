import unittest

from firmware_review import REF, REGISTER, candidate, check_register, check_scales, compare


class FirmwareReview(unittest.TestCase):
    def setUp(self):
        self.report = candidate()
        self.register = REGISTER.read_text(encoding="utf8")

    def test_reference(self):
        check_register(self.report, self.register)
        compare(self.report, self.report.replace("\n", "\r\n"))

    def test_feedback_routes(self):
        paths = (REGISTER.parent / "schematics/paths.csv").read_text(encoding="utf8")
        check_scales(self.report, paths)
        with self.assertRaisesRegex(ValueError, "E04B"):
            check_scales(self.report, paths.replace("TB1.17 QA2", "TB1.18 QA2"))
        with self.assertRaisesRegex(ValueError, "mux I/O 18"):
            check_scales(self.report.replace("MuxQ-A", "MuxQ-B", 1), paths)

    def test_alternate_routes(self):
        with self.assertRaisesRegex(ValueError, "I/O 10 .*StepGen 5"):
            compare(self.report, (REF / "7i95t_d.pin").read_text(encoding="ascii"))

    def test_report_corruption(self):
        row = next(line for line in self.report.splitlines() if line.startswith("TB4-14,15"))
        for change in ("", row + "\n" + row, row.replace("(In)", "(Out)"),
                       row.replace("RXData0", "RXData1")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                compare(self.report, self.report.replace(row, change))
        with self.assertRaisesRegex(ValueError, "StepGen expected"):
            compare(self.report, self.report.replace("6 of StepGen", "5 of StepGen"))

    def test_register_drift(self):
        for source, change in (("SG1 step", "SG0 step"), ("PWM0 DIR", "PWM1 DIR"),
                               ("OUT5 TB5.23/24", "OUT5 TB5.21/22"), ("| M06 |", "| M05 |")):
            with self.subTest(source=source), self.assertRaises(ValueError):
                check_register(self.report, self.register.replace(source, change))
