"""Time the GUI gate on synthetic local files without starting an interpreter."""
import argparse
import hashlib
import json
import platform
import statistics
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace


def trial(gate_type, root, sizes, repeats):
    ini = SimpleNamespace()
    for name, kib in (("ini_path", 16), ("tool_table", 64), ("parameter_file", 128)):
        target = root / name
        target.write_bytes(b"x" * (kib * 1024))
        setattr(ini, name, str(target))
    gate = gate_type(SimpleNamespace(controller_files=lambda: ini))
    block = b"x" * (1024 * 1024)
    samples = []
    for size in sizes:
        path = root / "program.bin"
        digest = hashlib.sha256()
        with path.open("wb") as stream:
            for _ in range(size):
                stream.write(block)
                digest.update(block)
        gate.loaded = SimpleNamespace(path=str(path), digest=digest.hexdigest())
        failure = gate._snapshot_problem(capture=True)
        if failure:
            raise RuntimeError(failure)
        timings = []
        for _ in range(repeats):
            start = time.perf_counter_ns()
            failure = gate._snapshot_problem()
            timings.append((time.perf_counter_ns() - start) / 1e6)
            if failure:
                raise RuntimeError(failure)
        samples.append(dict(mib=size, median_ms=statistics.median(timings),
                            max_ms=max(timings), samples_ms=timings))
        # Verify that the timed path includes setup files, not just the program.
        table = Path(ini.tool_table)
        with table.open("r+b") as stream:
            stream.write(b"y")
        if not gate._snapshot_problem():
            raise RuntimeError("tool replacement missed")
        with table.open("r+b") as stream:
            stream.write(b"x")
    return samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gui", type=Path, help="trusted review checkout")
    parser.add_argument("--mib", type=int, nargs="+", default=[1, 16, 64])
    parser.add_argument("--repeats", type=int, default=7)
    args = parser.parse_args()
    if args.repeats < 1 or min(args.mib) < 1:
        parser.error("sizes and repeats must be positive")
    source = args.gui.resolve() / "gui/program_gate.py"
    revision = hashlib.sha256(source.read_bytes()).hexdigest()
    sys.path.insert(0, str(args.gui.resolve()))
    from gui.program_gate import ProgramGate
    with tempfile.TemporaryDirectory() as tmp:
        results = trial(ProgramGate, Path(tmp), args.mib, args.repeats)
    print(json.dumps(dict(system=platform.system(), python=platform.python_version(),
                          gate_sha256=revision, warm_cache=results), indent=2))


if __name__ == "__main__":
    main()
