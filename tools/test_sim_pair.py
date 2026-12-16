"""Offline packaging and result checks. No LinuxCNC process."""
import hashlib
import subprocess
import sys
from io import BytesIO
from zipfile import ZipFile
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import sim_pair


class PairTests(unittest.TestCase):
    def test_portable_stage_without_checkout(self):
        fixture = b"G20\nM2\n"
        source = BytesIO()
        with ZipFile(source, "w") as archive:
            archive.writestr("tests/sim/test_sim_integration.py",
                             "\n".join(sim_pair.cam_names() + [hashlib.sha256(fixture).hexdigest()]))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = root / "pair.pyz"
            with patch("sim_pair.subprocess.check_output",
                       side_effect=[source.getvalue()] + [fixture] * 4) as git:
                sim_pair.pack(app)
                self.assertIn("core.autocrlf=false", git.call_args_list[0].args[0])
            subprocess.run([sys.executable, "-I", str(app), "trial"], cwd=root,
                           env={"PATH": "", **{k: v for k, v in sim_pair.os.environ.items()
                                               if k.upper() == "SYSTEMROOT"}},
                           check=True, capture_output=True)
            for name in sim_pair.cam_names():
                self.assertEqual((root / "trial/cam" / name).read_bytes(), fixture)

    def test_one_named_result(self):
        for body in ("", "<skipped/>", "<failure/>", "<error/>"):
            row = f'<testcase name="wanted">{body}</testcase>'
            xml = f"<testsuites><testsuite>{row}</testsuite></testsuites>"
            self.assertEqual(sim_pair.passed(StringIO(xml), "wanted"), not body)
            self.assertFalse(sim_pair.passed(StringIO(xml), "other"))
            self.assertFalse(sim_pair.passed(StringIO(xml.replace(row, row + row)), "wanted"))

    @patch.dict("os.environ", {"MILL_SIM_RESTART_VAR": "old", "PYTEST_ADDOPTS": "-x"})
    @patch("sim_pair.subprocess.run")
    def test_separate_sessions(self, launch):
        def fake(command, **kwargs):
            env = kwargs["env"]
            name = command[command.index("-k") + 1]
            self.assertNotIn("MILL_SIM_RESTART_VAR", env)
            self.assertNotIn("PYTEST_ADDOPTS", env)
            self.assertEqual("MILL_SIM_CAM_DIR" in env, name == sim_pair.CASES[0])
            self.assertEqual("MILL_SIM_WINDOW_RECOVERY" in env, name == sim_pair.CASES[1])
            Path(command[-1]).write_text(f'<testsuite><testcase name="{name}"/></testsuite>')
            return sim_pair.subprocess.CompletedProcess(command, 0)

        launch.side_effect = fake
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.print"):
            sim_pair.run(Path(tmp), Path("example"))
            self.assertEqual(launch.call_count, 3)
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.print"):
            launch.reset_mock()
            sim_pair.run(Path(tmp), Path("example"), interpreter_only=True)
            self.assertEqual(launch.call_count, 1)
            self.assertIn(sim_pair.ARC, launch.call_args.args[0])

    @patch("sim_pair.subprocess.run")
    def test_missing_report_stops_before_second_session(self, launch):
        launch.return_value.returncode = 0
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(SystemExit):
            sim_pair.run(Path(tmp), Path("example"))
        self.assertEqual(launch.call_count, 1)
