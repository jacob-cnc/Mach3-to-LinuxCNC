from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from restore_sources import permissions, restore


class PairedRestore(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "output"
        self.manifest = self.root / "inventory.json"
        self.archives = [self.root / f"{role}.zip" for role in ("main", "gui")]
        self.report = {"schema": 1}
        for role, path, mode in zip(("main", "gui"), self.archives, ("100644", "100755")):
            data = role.encode()
            self.report[role] = {"files": {"sub/run": {
                "sha256": sha256(data).hexdigest(), "size": len(data), "mode": mode}}}
            with ZipFile(path, "w") as archive:
                archive.writestr("sub/run", data)
        self.write_manifest()

    def write_manifest(self):
        data = json.dumps(self.report).encode()
        self.manifest.write_bytes(data)
        self.digest = sha256(data).hexdigest()

    def extract(self):
        return restore(self.manifest, self.digest, *self.archives, self.out)

    def test_separate_roots_and_git_modes(self):
        self.assertEqual(self.extract(), {"main": 1, "gui": 1})
        for role, expected in (("main", 0o644), ("gui", 0o755)):
            path = self.out / role / "sub/run"
            self.assertEqual(path.read_bytes(), role.encode())
            mode = self.report[role]["files"]["sub/run"]["mode"]
            self.assertEqual(permissions(mode), expected)
            if os.name == "posix":
                self.assertEqual(path.stat().st_mode & 0o777, expected)

    def test_preserve_previous_output(self):
        self.out.mkdir()
        note = self.out / "private"
        note.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            self.extract()
        self.assertEqual(list(self.out.iterdir()), [note])
        self.assertEqual(note.read_bytes(), b"keep")

    def test_changed_inventory(self):
        self.manifest.write_bytes(self.manifest.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "Inventory digest"):
            self.extract()
        self.assertFalse(self.out.exists())

    def test_preflight_second_archive_before_writing_first(self):
        with ZipFile(self.archives[1], "w") as archive:
            archive.writestr("sub/run", b"bad")
        with self.assertRaisesRegex(ValueError, "Digest mismatch"):
            self.extract()
        self.assertFalse(self.out.exists())

    def test_reject_non_relative_entries(self):
        entry = self.report["gui"]["files"]["sub/run"]
        for name in ("../outside", "/absolute", "d:/drive", "a\\b", "a/../b", "a//b",
                     "sub/CON.txt", "com1/log", "prefix/aux/data", "file.", "dir /data",
                     "a/b?", "sub/NUL", "sub/one:two", "log\x01.txt"):
            with self.subTest(name=name):
                self.report["gui"]["files"] = {name: entry}
                self.write_manifest()
                with self.assertRaisesRegex(ValueError, "Invalid inventory path"):
                    self.extract()
                self.assertFalse(self.out.exists())

    def test_integrated(self):
        archive = self.archives[1]
        self.report = dict(physical_release=False, files=self.report["gui"]["files"],
                           archive_sha256=sha256(archive.read_bytes()).hexdigest())
        self.write_manifest()
        def unpack():
            return restore(self.manifest, self.digest, archive, None, self.out)
        original = archive.read_bytes()
        archive.write_bytes(original + b"changed")
        with self.assertRaisesRegex(ValueError, "ZIP digest"):
            unpack()
        self.assertFalse(self.out.exists())
        archive.write_bytes(original)
        self.assertEqual(unpack(), {"review": 1})
        self.assertEqual((self.out / "sub/run").read_bytes(), b"gui")
        with self.assertRaises(FileExistsError):
            unpack()
