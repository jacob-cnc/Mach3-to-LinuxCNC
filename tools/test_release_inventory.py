import hashlib
from pathlib import Path
import tempfile
import unittest
import warnings
from zipfile import ZipFile

from release_inventory import check_script, verify_zip


class LaunchTest(unittest.TestCase):
    def test_script(self):
        good = b"#!/usr/bin/env bash\nexit 0\n"
        check_script("launch", "100755", good)
        for mode, data in (("100644", good), ("100755", good.replace(b"\n", b"\r\n")),
                           ("100755", good[2:]), ("100755", good + b"\0")):
            with self.assertRaisesRegex(ValueError, "Review script"):
                check_script("launch", mode, data)


class ArchiveTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "review.zip"
        self.files = {"drawing": dict(size=3, sha256=hashlib.sha256(b"abc").hexdigest())}

    def check(self, entries):
        with ZipFile(self.path, "w") as archive:
            for name, data in entries:
                archive.writestr(name, data)
        verify_zip(self.path, self.files)

    def test_exact(self):
        self.check([("drawing", b"abc")])

    def test_same_size_edit(self):
        with self.assertRaisesRegex(ValueError, "Digest mismatch"):
            self.check([("drawing", b"abd")])

    def test_truncation(self):
        with self.assertRaisesRegex(ValueError, "Size mismatch"):
            self.check([("drawing", b"ab")])

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "Missing files"):
            self.check([])

    def test_extra(self):
        with self.assertRaisesRegex(ValueError, "unexpected"):
            self.check([("drawing", b"abc"), ("settings", b"a")])

    def test_duplicate(self):
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="Duplicate name")
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                self.check([("drawing", b"abc")] * 2)
