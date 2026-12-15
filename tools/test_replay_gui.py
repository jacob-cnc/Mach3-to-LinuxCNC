import contextlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch as patch_env

from replay_gui import parse, replay


class ReplayTest(unittest.TestCase):
    def test_queue_format(self):
        base, patch, tree = "base " + "a"*40, "patch " + "b"*40, "tree " + "c"*40
        for rows in ([], [patch, tree], [base, tree], [base, patch],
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
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(replay(root, queue), tree)
            with self.assertRaisesRegex(ValueError, "expected"):
                replay(root, queue.replace(tree, "0"*40))
            with self.assertRaisesRegex(ValueError, "could not be replayed"):
                replay(root, queue.replace(patch, "f"*40))
            self.assertEqual(os.environ.get("GIT_INDEX_FILE"), old_index)
            self.assertEqual(git("rev-parse", "HEAD").decode(), patch)
            self.assertEqual(git("write-tree"), staged)
            self.assertEqual(path.read_bytes(), b"local draft\n")
