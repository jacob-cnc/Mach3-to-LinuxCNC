import hashlib
from pathlib import Path
import tempfile
import unittest
import warnings
from zipfile import ZipFile

from release_inventory import MESA, MESA_REQUIRED, check_mesa, check_script, verify_zip


class MesaTest(unittest.TestCase):
    def setUp(self):
        self.files = {}
        self.rows = {}
        for name in MESA_REQUIRED:
            digest = hashlib.sha256(name.encode()).hexdigest()
            self.files[MESA + name] = dict(size=len(name), sha256=digest)
            self.rows[name] = f"{digest}  {name}\n".encode()
        self.data = b"".join(self.rows.values())

    def test_complete(self):
        check_mesa(self.data, self.files)

    def test_missing_pair_member_even_if_list_also_changed(self):
        name = "7i95t/7i95t_1pwmd.pin"
        del self.files[MESA + name]
        with self.assertRaisesRegex(ValueError, "Missing Mesa checksums"):
            check_mesa(self.data.replace(self.rows[name], b""), self.files)

    def test_reference_bytes(self):
        for name in self.files:
            for bad in (None, dict(size=0, sha256=self.files[name]["sha256"]),
                        dict(size=self.files[name]["size"], sha256="0" * 64)):
                with self.subTest(name=name, bad=bad), self.assertRaisesRegex(
                        ValueError, "Mesa reference"):
                    check_mesa(self.data, {**self.files, name: bad})

    def test_bad_list(self):
        for extra in (self.data, b"malformed\n", b"abc  SHA256SUMS\n"):
            with self.assertRaisesRegex(ValueError, "Invalid or duplicate"):
                check_mesa(self.data + extra, self.files)

    def test_unlisted(self):
        with self.assertRaisesRegex(ValueError, "Missing Mesa checksums"):
            check_mesa(self.data, {**self.files, MESA + "new.pin": {}})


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
