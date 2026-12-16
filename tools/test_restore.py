import hashlib
import json
import os
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest

from check_restore import check_mode, verify


class Restore(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "sub" / "model"
        self.path.parent.mkdir()
        self.path.write_bytes(b"abc")
        if os.name == "posix":
            self.path.chmod(0o644)
        self.expected = {"sub/model": dict(size=3, mode="100644",
                                           sha256=hashlib.sha256(b"abc").hexdigest())}

    def test_clean(self):
        self.assertEqual(verify(self.root, self.expected), 1)

    def test_link_to_backup_with_matching_bytes(self):
        backup = self.root / "backup"
        backup.hardlink_to(self.path)
        expected = {"model": self.expected["sub/model"]}
        with self.assertRaisesRegex(ValueError, "Hard link"):
            verify(self.path.parent, expected)
        backup.unlink()
        self.assertEqual(verify(self.path.parent, expected), 1)

    def test_changed(self):
        self.path.write_bytes(b"abd")
        with self.assertRaisesRegex(ValueError, "Changed"):
            verify(self.root, self.expected)

    def test_missing(self):
        self.path.unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            verify(self.root, self.expected)

    def test_leftover(self):
        (self.root / "old.py").touch()
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            verify(self.root, self.expected)

    @unittest.skipUnless(os.name == "posix", "POSIX executable mode")
    def test_wrong_executable(self):
        self.path.chmod(0o755)
        with self.assertRaisesRegex(ValueError, "POSIX mode"):
            verify(self.root, self.expected)

    def test_integrated_recheck(self):
        with tempfile.TemporaryDirectory() as folder:
            inventory = Path(folder) / "review.json"
            data = json.dumps(dict(tree="fixture", physical_release=False, files=self.expected)).encode()
            inventory.write_bytes(data)
            cmd = [sys.executable, "-B", str(Path(__file__).with_name("check_restore.py")),
                   str(inventory), str(self.root)]

            def run(*args):
                return subprocess.run(cmd + list(args), capture_output=True, text=True)

            key = hashlib.sha256(data).hexdigest()
            self.assertIn("1 restored files match", run("--sha256", key).stdout)
            self.assertIn("Provide an engineering", run().stderr)
            self.assertIn("digest mismatch", run("--sha256", "0" * 64).stderr)
            self.path.write_bytes(b"xyz")
            self.assertIn("Changed file sub/model", run("--sha256", key).stderr)

    def test_permission_masks(self):
        check_mode("launch", 0o100755, "100755")
        check_mode("data", 0o100644, "100644")
        for actual in (0o655, 0o754, 0o775, 0o4755, 0o2755, 0o1755):
            with self.assertRaisesRegex(ValueError, "POSIX mode"):
                check_mode("launch", actual, "100755")
        with self.assertRaisesRegex(ValueError, "POSIX mode"):
            check_mode("data", 0o666, "100644")
