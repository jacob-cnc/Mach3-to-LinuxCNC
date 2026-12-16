import unittest

from check_sim_contract import check_wheels


def fixture():
    lines = [
        "net jog-select-code jog-select-u.out => mux-gen.00.sel-int mux-gen.01.sel-int mux-gen.02.sel-int",
        "net jog-scale-incr mux-gen.00.out-float => jog-scale-mux.in0",
        "net jog-scale-vel mux-gen.01.out-float => jog-scale-mux.in1",
        "net jog-select-valid mux-gen.02.out-bit => jog-ok-c.in1",
        "net jog-scale jog-scale-mux.out => axis.x.jog-scale axis.y.jog-scale axis.z.jog-scale",
    ]
    for name in "motion-controller jog-select-u mux-gen.00 mux-gen.01 mux-gen.02 jog-scale-mux".split():
        lines.append(f"addf {name} servo-thread")
    for prefix, values in [
        ("00.in-float", "0 .0001 .001 .01 .1 0 0"),
        ("01.in-float", "0 .0005 .002 .01 .04 0 0"),
        ("02.in-bit", "0 1 1 1 1 0 0"),
    ]:
        for i, value in enumerate(values.split()):
            lines.append(f"setp mux-gen.{prefix}-{i:02} {value}")
    return [line.split() for line in lines]


class WheelContract(unittest.TestCase):
    def test_order(self):
        rows = fixture()
        self.assertEqual(check_wheels(rows), [])
        rows.append(rows.pop(6))
        self.assertEqual(check_wheels(rows), ["mux-gen.00", "mux-gen.01", "mux-gen.02"])

    def test_insert_before_motion(self):
        rows = fixture()
        for i in range(6, 11):
            rows[i].append(str(i - 5))
        self.assertEqual(check_wheels(rows), [])
        rows[7][-1] = "1"
        self.assertEqual(check_wheels(rows), ["mux-gen.00"])
        rows[7][-1] = "99"
        with self.assertRaisesRegex(ValueError, "servo position"):
            check_wheels(rows)

    def test_routing(self):
        for i in range(5):
            rows = fixture()
            rows[i].pop()
            with self.assertRaisesRegex(ValueError, "routing"):
                check_wheels(rows)

    def test_every_entry(self):
        for i in range(1, 22):
            rows = fixture()
            rows[-i][-1] = "9"
            with self.assertRaisesRegex(ValueError, "lookup"):
                check_wheels(rows)

    def test_duplicate_setting_or_missing_function(self):
        rows = fixture()
        with self.assertRaisesRegex(ValueError, "lookup"):
            check_wheels(rows + rows[-1:])
        rows.pop(6)
        with self.assertRaisesRegex(ValueError, "scheduling"):
            check_wheels(rows)
