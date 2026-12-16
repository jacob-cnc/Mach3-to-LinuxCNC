"""Offline setup contract. The fixture supplies both interpreters and never runs pip."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(shutil.which("bash"), "needs bash")
@unittest.skipIf(os.name == "nt", "Linux setup script: Windows CI's bash cannot run the "
                 "fixture's POSIX interpreters (runs on the Linux checks)")
class SetupContract(unittest.TestCase):
    def test_modes_and_exit_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tools").mkdir()
            shutil.copyfile(Path(__file__).resolve().parents[2] / "tools/setup_mill_venv.sh",
                            root / "tools/setup_mill_venv.sh")
            for suffix in ("", "-test"):
                py = root / (".venv-mill" + suffix) / "bin/python"
                py.parent.mkdir(parents=True)
                py.write_bytes(b'''#!/usr/bin/env bash
echo "${0##*.venv-mill} $*" >> calls
if [[ "$1" == tools/check_mill_runtime.py ]]; then exit "$CHECK_RESULT"; fi
''')
                py.chmod(0o755)
            calls = root / "calls"

            def invoke(*args, status=0):
                calls.write_bytes(b"")
                return subprocess.run(["bash", "tools/setup_mill_venv.sh", *args], cwd=root,
                                      env=dict(os.environ, CHECK_RESULT=str(status)),
                                      capture_output=True).returncode

            for args in [("--typo",), ("--test", "extra"), ("",)]:
                with self.subTest(invalid=args):
                    self.assertEqual(invoke(*args), 2)
                    self.assertEqual(calls.read_bytes(), b"")
            for args, suffix, req in [((), "", "mill"), (("--test",), "-test", "test")]:
                for code in (0, 7):
                    self.assertEqual(invoke(*args, status=code), code)
                    py = suffix + "/bin/python "
                    self.assertEqual(calls.read_text().splitlines(), [
                        py + "-m pip install -r runtime/requirements-" + req + ".txt",
                        py + "-m pip check",
                        py + "tools/check_mill_runtime.py" + (" --test" if args else ""),
                    ])
