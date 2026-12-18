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
if [[ "$1 $2" == "-m pip" && "$3" == check && -n "$PIP_CHECK_OUT" ]]; then
    printf '%s\n' "$PIP_CHECK_OUT"; exit 1; fi
if [[ "$1" == -c ]]; then exit "${DEBCONF_IMPORT:-0}"; fi
''')
                py.chmod(0o755)
            calls = root / "calls"

            def invoke(*args, status=0, pip_out="", debconf=0):
                calls.write_bytes(b"")
                return subprocess.run(["bash", "tools/setup_mill_venv.sh", *args], cwd=root,
                                      env=dict(os.environ, CHECK_RESULT=str(status),
                                               PIP_CHECK_OUT=pip_out,
                                               DEBCONF_IMPORT=str(debconf)),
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

            known = "apt-listchanges 4.8 requires debconf, which is not installed."
            with self.subTest("known Debian 13 false positive is ignored"):
                self.assertEqual(invoke(pip_out=known), 0)
                self.assertIn("/bin/python tools/check_mill_runtime.py", calls.read_text())
            with self.subTest("not ignored when debconf does not import"):
                self.assertEqual(invoke(pip_out=known, debconf=1), 1)
            with self.subTest("any other complaint still fails"):
                self.assertEqual(invoke(pip_out=known + "\nfoo 1.0 requires bar, which is not installed."), 1)
                self.assertNotIn("check_mill_runtime", calls.read_text())
            with self.subTest("future apt-listchanges version is still tolerated"):
                self.assertEqual(invoke(pip_out=known.replace("4.8", "5.0.1")), 0)
            with self.subTest("another package wanting debconf still fails"):
                self.assertEqual(invoke(pip_out=known.replace("apt-listchanges", "foo")), 1)
