import tempfile
import unittest
from pathlib import Path

from cam_review import review
from check_staged_cam import compare, compare_digest, read_report, verify_revisions


class Revisions(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.paths = [Path(folder.name) / n for n in ("source", "raw", "edit", "new")]
        self.data = [b"\x00\xff", b"(A)\n(B)\n", b"(operator)\n(B)\n", b"(A)\n(C)\n"]
        for path, data in zip(self.paths, self.data):
            path.write_bytes(data)

    def test_run_digest(self):
        report = {"files": {"reconciled": {"sha256": "ab" * 32}}}
        self.assertTrue(compare_digest(report, "AB" * 32)["matches"])
        self.assertFalse(compare_digest(report, "ac" * 32)["matches"])
        for bad in ("ab" * 31, "z" * 64, "ab" * 32 + " ", None):
            with self.assertRaises(ValueError):
                compare_digest(report, bad)

    def test_reconciliation_preserves_review_requirement(self):
        final = self.paths[0].with_name("final")
        final.write_bytes(b"(operator)\n(C)\n")
        report = review(*self.paths, reconciled=final)
        self.assertTrue(report["review_required"])
        self.assertIn("+(operator)", report["changes_from_regenerated"])
        self.assertIn("+(C)", report["changes_from_edited"])
        self.assertEqual(report["files"]["reconciled"]["name"], "final")
        with self.assertRaises(ValueError):
            review(*self.paths, reconciled=self.paths[-1])

    def test_staged_copy_uses_saved_digest(self):
        final = self.paths[0].with_name("final")
        staged = final.with_name("selected")
        final.write_bytes(b"(operator)\n(C)\n")
        staged.write_bytes(final.read_bytes())
        report = review(*self.paths, reconciled=final)
        final.write_bytes(b"(changed later)\n")
        self.assertTrue(compare(report, staged)["matches"])
        for data in (final.read_bytes(), self.data[2], b"(operator)\r\n(C)\r\n"):
            staged.write_bytes(data)
            self.assertFalse(compare(report, staged)["matches"])
        with self.assertRaises(KeyError):
            compare(review(*self.paths), staged)
        report["files"]["reconciled"]["sha256"] = "bad"
        with self.assertRaises(ValueError):
            compare(report, staged)

    def test_full_review_replay(self):
        final = self.paths[0].with_name("final")
        final.write_bytes(b"(operator)\n(C)\n")
        paths = [*self.paths, final]
        report = review(*self.paths, reconciled=final, job="plate", origin="G54",
                        units="inch", tools="T1", post="generic")
        verify_revisions(report, *paths)
        for path in paths:
            data = path.read_bytes()
            path.write_bytes(data + b"\n")
            with self.assertRaisesRegex(ValueError, "reproduce"):
                verify_revisions(report, *paths)
            path.write_bytes(data)
        for change in (dict(operator_edits=[]), dict(review_required=1), dict(job={})):
            with self.assertRaises(ValueError):
                verify_revisions({**report, **change}, *paths)

    def test_duplicate_digest(self):
        path = self.paths[0].with_name("review.json")
        path.write_text('{"files":{"reconciled":{"sha256":"a","sha256":"b"}}}')
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            read_report(path)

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
