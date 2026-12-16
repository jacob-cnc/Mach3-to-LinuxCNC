"""Run only the offline GUI suites with a private, line-flushed phase journal."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time


SUITES = ("tests/logic", "tests/backend", "tests/gui")


def collect(folder):
    """Collect in a separate interpreter without running the test bodies."""
    import pytest

    class Listing:
        def pytest_collection_finish(self, session):
            self.nodes = [item.nodeid for item in session.items]

    sys.path.insert(0, str(Path.cwd()))
    listing = Listing()
    status = pytest.main([*SUITES, "--collect-only", "-q", "-p", "no:cacheprovider"],
                         plugins=[listing])
    if status:
        return status
    if not listing.nodes or len(listing.nodes) != len(set(listing.nodes)):
        raise ValueError("Empty or duplicate independent collection")
    with (folder / "independent.json").open("x", encoding="utf8") as stream:
        json.dump(listing.nodes, stream)
    return 0


def child(folder, expression):
    import pytest

    class Journal:
        def record(self, phase, node="", **details):
            print(json.dumps(dict(time_ns=time.time_ns(), phase=phase, node=node, **details)),
                  file=stream, flush=True)

        def pytest_collection_finish(self, session):
            self.record("selected", nodes=[item.nodeid for item in session.items])

        @pytest.hookimpl(tryfirst=True)
        def pytest_runtest_setup(self, item):
            self.record("setup", item.nodeid)

        @pytest.hookimpl(tryfirst=True)
        def pytest_runtest_call(self, item):
            self.record("call", item.nodeid)

        @pytest.hookimpl(tryfirst=True)
        def pytest_runtest_teardown(self, item):
            self.record("teardown", item.nodeid)

        def pytest_runtest_logreport(self, report):
            self.record("result", report.nodeid, when=report.when, outcome=report.outcome)

    sys.path.insert(0, str(Path.cwd()))
    args = [*SUITES, "-p", "no:cacheprovider",
            "-q", "--tb=short", "--show-capture=no"]
    if expression:
        args.extend(["-k", expression])
    with (folder / "phases.jsonl").open("x", encoding="utf8") as stream:
        journal = Journal()
        journal.record("collect", python=sys.version, pytest=pytest.__version__)
        status = pytest.main(args, plugins=[journal])
        journal.record("return", status=int(status))
        return status


def run(gui, folder, expression="", *, independent=False):
    if independent and expression:
        raise ValueError("Independent collection requires the full offline suite")
    gui, folder = gui.resolve(strict=True), folder.resolve()
    if folder.is_relative_to(gui):
        raise ValueError("Keep the trace outside the GUI tree")
    folder.mkdir(mode=0o700)
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTEST_QT_API="pyqt5",
               PYTHONNOUSERSITE="1")
    env.pop("PYTEST_ADDOPTS", None)
    if os.name == "nt" and env.get("TEMP", "")[1:3] == ":\\":
        env["TMPDIR"] = env["TMP"] = env["TEMP"] = "\\\\?\\" + env["TEMP"]
    command = [sys.executable, "-IB", "-X", "faulthandler", str(Path(__file__).resolve())]
    if independent:
        with (folder / "collection.log").open("xb") as log:
            subprocess.run([*command, "--collect", str(folder)], cwd=gui, env=env,
                           stdout=log, stderr=subprocess.STDOUT, check=True)
    with (folder / "pytest.log").open("xb") as log:
        result = subprocess.run([*command, "--child", str(folder), expression],
                                cwd=gui, env=env, stdout=log, stderr=subprocess.STDOUT)
    (folder / "exit.json").write_text(json.dumps(dict(returncode=result.returncode,
                                                      expression=expression,
                                                      independent=independent)), encoding="utf8")
    return result.returncode


if __name__ == "__main__":
    if sys.argv[1:2] == ["--collect"]:
        sys.exit(collect(Path(sys.argv[2])))
    if sys.argv[1:2] == ["--child"]:
        sys.exit(child(Path(sys.argv[2]), sys.argv[3]))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gui", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("-k", default="")
    parser.add_argument("--independent", action="store_true",
                        help="Collect the full offline suite separately before running")
    options = parser.parse_args()
    code = run(options.gui, options.output, options.k, independent=options.independent)
    print("Offline pytest exit", code, "evidence in", options.output)
    sys.exit(0 if code == 0 else 1)
