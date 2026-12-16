"""Offline checks of result handling only. No LinuxCNC process."""
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import sim_pair


class PairTests(unittest.TestCase):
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
        self.assertEqual(launch.call_count, 2)

    @patch("sim_pair.subprocess.run")
    def test_missing_report_stops_before_second_session(self, launch):
        launch.return_value.returncode = 0
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(SystemExit):
            sim_pair.run(Path(tmp), Path("example"))
        self.assertEqual(launch.call_count, 1)
