import contextlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile
from unittest.mock import patch as patch_env

from replay_gui import parse, replay, verify_copy


class ReplayTest(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows extended drive paths")
    def test_extended_temporary_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            if tmp.startswith("\\\\?\\"):
                tmp = tmp[4:]
            if not os.path.splitdrive(tmp)[0].endswith(":"):
                self.skipTest("Needs a drive-backed temporary directory")
            with patch_env.object(tempfile, "tempdir", "\\\\?\\" + tmp):
                self.test_replay_preserves_active_index_and_files()

    def test_linked_archive_entry_is_not_a_regular_copy(self):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as z:
            link = zipfile.ZipInfo("link")
            link.create_system = 3
            link.external_attr = 0o120777 << 16
            z.writestr(link, b"target")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "link").write_bytes(b"target")
            with self.assertRaisesRegex(ValueError, "linked entry"):
                verify_copy(Path(tmp), archive.getvalue())

    def test_queue_format(self):
        base, patch, tree = "base " + "a"*40, "patch " + "b"*40, "tree " + "c"*40
        self.assertEqual(len(parse(base + "\n" + tree)), 2)
        for rows in ([], [patch, tree], [base, patch],
                     [base, patch, patch, tree], [base, "patch HEAD", tree],
                     [base, patch, tree, "base " + "d"*40]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                parse("\n".join(rows))

    def test_replay_preserves_active_index_and_files(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        with tempfile.TemporaryDirectory() as tmp, patch_env.dict(os.environ, env, clear=True):
            root = Path(tmp)
            def git(*args):
                return subprocess.check_output(
                    ["git", "-c", "user.name=Test", "-c", "user.email=test@localhost",
                     "-c", "commit.gpgSign=false", "-c", "core.autocrlf=false",
                     "-c", f"core.hooksPath={root / 'unused'}", *args], cwd=root).strip()

            git("init", "-q")
            path = root / "file"
            path.write_bytes(b"base\n")
            git("add", "file")
            git("commit", "-qm", "base")
            base = git("rev-parse", "HEAD").decode()
            path.write_bytes(b"next\n")
            git("commit", "-qam", "proposal")
            patch = git("rev-parse", "HEAD").decode()
            tree = git("write-tree").decode()
            path.write_bytes(b"staged\n")
            git("add", "file")
            staged = git("write-tree")
            path.write_bytes(b"local draft\n")
            old_index = os.environ.get("GIT_INDEX_FILE")
            queue = f"base {base}\npatch {patch}\ntree {tree}\n"
            extracted = root / "extracted"
            extracted.mkdir()
            copy = extracted / "file"
            with contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(ValueError, "Missing file"):
                    replay(root, queue, extracted)
                copy.write_bytes(b"next\r\n")
                with self.assertRaisesRegex(ValueError, "Changed file"):
                    replay(root, queue, extracted)
                copy.write_bytes(b"next\n")
                self.assertEqual(replay(root, queue, extracted), tree)
                (extracted / "untracked").write_bytes(b"")
                with self.assertRaisesRegex(ValueError, "Unexpected file"):
                    replay(root, queue, extracted)
            with self.assertRaisesRegex(ValueError, "expected"):
                replay(root, queue.replace(tree, "0"*40))
            with self.assertRaisesRegex(ValueError, "could not be replayed"):
                replay(root, queue.replace(patch, "f"*40))
            self.assertEqual(os.environ.get("GIT_INDEX_FILE"), old_index)
            self.assertEqual(git("rev-parse", "HEAD").decode(), patch)
            self.assertEqual(git("write-tree"), staged)
            self.assertEqual(path.read_bytes(), b"local draft\n")
