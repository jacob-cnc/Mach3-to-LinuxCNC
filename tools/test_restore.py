import hashlib
import os
from pathlib import Path
import tempfile
import unittest

from check_restore import verify


class Restore(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "sub" / "model"
        self.path.parent.mkdir()
        self.path.write_bytes(b"abc")
        self.expected = {"sub/model": dict(size=3, mode="100644",
                                           sha256=hashlib.sha256(b"abc").hexdigest())}

    def test_clean(self):
        self.assertEqual(verify(self.root, self.expected), 1)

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
        with self.assertRaisesRegex(ValueError, "Executable"):
            verify(self.root, self.expected)
