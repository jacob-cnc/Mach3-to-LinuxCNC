import tempfile
import unittest
from pathlib import Path

from cam_review import review


class Revisions(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.paths = [Path(folder.name) / n for n in ("source", "raw", "edit", "new")]
        self.data = [b"\x00\xff", b"(A)\n(B)\n", b"(operator)\n(B)\n", b"(A)\n(C)\n"]
        for path, data in zip(self.paths, self.data):
            path.write_bytes(data)

    def test_independent_changes(self):
        result = review(*self.paths, job="plate")
        self.assertTrue(result["review_required"])
        self.assertIn("+(operator)", result["operator_edits"])
        self.assertIn("+(C)", result["cam_changes"])
        self.assertIn("-(operator)", result["replacing_edited"])
        self.assertEqual([p.read_bytes() for p in self.paths], self.data)

    def test_byte_changes_survive_normalization(self):
        self.paths[-1].write_bytes(self.data[2].replace(b"\n", b"\r\n"))
        result = review(*self.paths)
        self.assertTrue(result["review_required"])
        self.assertFalse(result["replacing_edited"])
        self.paths[-1].write_bytes(self.data[2])
        self.assertFalse(review(*self.paths)["review_required"])

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            review(*self.paths[:3], self.paths[2])
        for data in (b"", b"\x00", b"\xff", b"  "):
            self.paths[-1].write_bytes(data)
            with self.assertRaises(ValueError):
                review(*self.paths)
