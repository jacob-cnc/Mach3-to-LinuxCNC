"""P9.1 offline shift rehearsal. Uses only a trusted GUI tree's mock and fake clock."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class Shift(unittest.TestCase):
    def trace(self, program):
        clock = FakeClock()
        backend = MockBackend(clock=clock)
        cold = backend.poll()
        self.assertFalse(cold.all_homed or cold.program_file or cold.pending_start_request)
        setup = ready(backend, clock)
        self.assertTrue(setup.all_homed)
        self.assertTrue(backend.load_program(str(program)).ok)
        run(backend, clock, 0.1)
        backend.panel_buttons(start=True)
        request = run(backend, clock, 0.1).pending_start_request
        self.assertTrue(request)
        self.assertTrue(backend.run_program(request).ok)
        backend.panel_buttons(start=False)
        samples = []
        for _ in range(400):
            snap = run(backend, clock, 0.02)
            self.assertEqual(snap.program_file, str(program))
            self.assertEqual(snap.offsets, setup.offsets)
            self.assertEqual(snap.tools, setup.tools)
            self.assertIn(snap.program_state, (ProgramState.RUNNING, ProgramState.IDLE))
            samples.append([snap.program_state.value, *[a.machine_in for a in snap.axes]])
            if snap.program_state == ProgramState.IDLE:
                break
        self.assertEqual(snap.program_state, ProgramState.IDLE)
        self.assertEqual(snap.program_units, program.read_text().split()[0])
        self.assertTrue(backend.machine_off().ok)
        self.assertEqual(run(backend, clock, 0.1).power, PowerState.OFF)
        return dict(digest=hashlib.sha256(program.read_bytes()).hexdigest(), samples=samples)

    def process_pair(self, program, digest):
        traces = []
        for _ in range(2):
            child = subprocess.run(
                [sys.executable, "-IB", str(Path(__file__).resolve()), gui,
                 "--trace", str(program)], cwd=program.parent, capture_output=True,
                text=True, timeout=60)
            self.assertEqual(child.returncode, 0, child.stderr)
            report = json.loads(child.stdout)
            self.assertEqual(report["digest"], digest.hex())
            traces.append(report["samples"])
        self.assertEqual(*traces)
        check_path(traces[0])
        print(program.read_text().split()[0], len(traces[0]), "matching restart samples")
        return traces[0]

    def rehearse(self, program, interrupt):
        clock = FakeClock()
        backend = MockBackend(clock=clock)

        def tick(seconds=0.1):
            return run(backend, clock, seconds)

        cold = backend.poll()
        self.assertFalse(cold.all_homed)
        self.assertFalse(cold.program_file)
        self.assertEqual(cold.pending_start_request, 0)
        setup = ready(backend, clock)
        self.assertTrue(setup.all_homed)
        self.assertTrue(backend.load_program(str(program)).ok)
        tick()
        backend.panel_buttons(start=True)
        request = tick().pending_start_request
        self.assertTrue(request)
        self.assertTrue(backend.run_program(request).ok)
        backend.panel_buttons(start=False)
        self.assertEqual(tick(0.3).program_state, ProgramState.RUNNING)
        if interrupt:
            backend.panel_buttons(pause=True)
            held = tick(0.3)
            self.assertEqual(held.program_state, ProgramState.PAUSED)
            backend.panel_buttons(pause=False)
            tick()
            position = tuple(a.machine_in for a in held.axes)
            self.assertGreater(position[0], 0.0)
            self.assertLess(position[0], 0.25)
            self.assertEqual(position[1:], (0.0, 0.0))
            count = len(backend.command_log)
            backend.disconnect()
            backend.panel_buttons(start=True)
            backend.panel_turn(0, 30)
            self.assertFalse(tick().connected)
            backend.reconnect()
            restored = tick(0.5)
            # The mock publishes a sequence number, including consumed requests.
            self.assertEqual(restored.pending_start_request, request)
            self.assertEqual(restored.program_state, ProgramState.PAUSED)
            self.assertEqual(tuple(a.machine_in for a in restored.axes), position)
            self.assertEqual(len(backend.command_log), count)
            backend.panel_buttons(start=False)
            tick()
            backend.panel_buttons(start=True)
            self.assertEqual(tick().program_state, ProgramState.RUNNING)
            backend.panel_buttons(start=False)
        final = tick(8.0)
        self.assertEqual(final.program_state, ProgramState.IDLE)
        self.assertEqual(final.offsets, setup.offsets)
        self.assertEqual(final.tools, setup.tools)
        self.assertEqual(final.program_units, program.read_text().split()[0])
        coordinates = tuple(a.machine_in for a in final.axes)
        for value, target in zip(coordinates, (0.25, 0.5, 0.0), strict=True):
            self.assertAlmostEqual(value, target, places=8)
        self.assertTrue(backend.machine_off().ok)
        self.assertEqual(tick().power, PowerState.OFF)
        return coordinates

    def single_block_recovery(self, program):
        clock = FakeClock()
        backend = MockBackend(clock=clock)

        def tick(seconds=0.1):
            return run(backend, clock, seconds)

        ready(backend, clock)
        self.assertTrue(backend.load_program(str(program)).ok)
        tick()
        backend.panel_buttons(start=True)
        request = tick().pending_start_request
        self.assertTrue(backend.run_program(request).ok)
        backend.panel_buttons(start=False)
        tick(0.3)
        backend.panel_buttons(pause=True)
        self.assertEqual(tick().program_state, ProgramState.PAUSED)
        backend.panel_buttons(pause=False)
        tick()
        self.assertTrue(backend.set_single_block(True).ok)
        held = tick()
        self.assertEqual(held.program_state, ProgramState.STEP_WAIT)
        self.assertGreater(held.axes[0].machine_in, 0)
        self.assertLess(held.axes[0].machine_in, 0.25)
        backend.inject_stale(True)
        backend.panel_buttons(start=True)
        tick(0.02)
        backend.inject_stale(False)
        recovered = tick(6)
        self.assertEqual(recovered.axes, held.axes)
        self.assertEqual(recovered.program_state, ProgramState.STEP_WAIT)
        if log_path:
            backend.disconnect()
            tick()
            refused = backend.run_program(request)
            self.assertFalse(refused.ok)
            self.assertIn("not connected", refused.reason.lower())
            backend.reconnect()
            restored = tick(6)
            self.assertEqual(restored.axes, held.axes)
            self.assertEqual(restored.program_state, ProgramState.STEP_WAIT)
            self.assertEqual(restored.pending_start_request, request)

        # Hold longer than both moves combined. Only one block may advance.
        for x, y in ((0.25, 0), (0.25, 0.5)):
            backend.panel_buttons(start=False)
            tick()
            backend.panel_buttons(start=True)
            result = tick(6)
            self.assertEqual(result.program_state, ProgramState.STEP_WAIT)
            self.assertEqual(result.pending_start_request, request)
            for axis, target in zip(result.axes, (x, y, 0), strict=True):
                self.assertAlmostEqual(axis.machine_in, target, places=8)
        backend.panel_buttons(start=False)
        tick()
        backend.panel_buttons(start=True)
        self.assertEqual(tick().program_state, ProgramState.IDLE)
        backend.panel_buttons(start=False)
        self.assertTrue(backend.machine_off().ok)
        self.assertEqual(tick().power, PowerState.OFF)
        if log_path:
            rows = [[res.request_id, res.command, res.status.value,
                     args.replace(str(program), "<fixture>"), res.reason]
                    for _, res, args in backend.command_log]
            self.assertEqual(len({row[0] for row in rows}), len(rows))
            self.assertEqual(sum(row[0] == refused.request_id for row in rows), 1)
            self.assertEqual([row[1] for row in rows], [
                "estop_reset", "machine_on", "home_all", "load_program",
                "run_program", "set_single_block", "run_program", "machine_off"])
            self.assertEqual([row[2] for row in rows], ["accepted"] * 6 + ["rejected", "accepted"])
            self.assertEqual(rows[4][3], rows[6][3])
            recorded[program.read_text().split()[0]] = rows

    def fault_recovery(self, program, units, x, y, feed):
        clock = FakeClock()
        backend = MockBackend(clock=clock)
        ready(backend, clock)
        bad = program.with_name("fault.ngc")
        bad.write_bytes((f"{units} G90\nS500 M3 M8\nG1 X{x} F{feed}\n"
                         f"G1 Y{y} F0\nS900 M3\nM2\n").encode())
        self.assertTrue(backend.load_program(str(bad)).ok)
        backend.panel_buttons(start=True)
        request = run(backend, clock, .1).pending_start_request
        self.assertTrue(backend.run_program(request).ok)
        active = run(backend, clock, .3)
        self.assertEqual(active.program_state, ProgramState.RUNNING)
        self.assertTrue(active.spindle_dir and active.flood_requested)
        messages = []
        for _ in range(120):
            snap = run(backend, clock, .02)
            messages.extend(snap.messages)
            if snap.program_state == ProgramState.IDLE:
                break
        self.assertTrue(any("feed move with F0" in m for m in messages), messages)
        self.assertTrue(backend.load_program(str(program)).ok)

        def stopped(state):
            self.assertEqual(state.program_state, ProgramState.IDLE)
            self.assertEqual(state.pending_start_request, request)
            self.assertEqual(state.spindle_rpm_cmd, 0)
            self.assertFalse(state.spindle_dir or state.flood_requested or state.mist_requested)
            self.assertFalse(any(axis.moving for axis in state.axes))
            self.assertAlmostEqual(state.axes[0].machine_in, .25)
            self.assertAlmostEqual(state.axes[1].machine_in, 0)

        stopped(snap)
        for _ in range(300):
            held = run(backend, clock, .02)
            stopped(held)
            self.assertEqual(held.program_file, str(program))
        self.assertFalse(backend.run_program(request).ok)
        backend.panel_buttons(start=False)
        run(backend, clock, .1)
        backend.panel_buttons(start=True)
        fresh = run(backend, clock, .1).pending_start_request
        self.assertGreater(fresh, request)
        self.assertTrue(backend.run_program(fresh).ok)
        backend.panel_buttons(start=False)
        done = run(backend, clock, 5)
        self.assertEqual(done.program_state, ProgramState.IDLE)
        self.assertAlmostEqual(done.axes[1].machine_in, .5)
        self.assertTrue(backend.machine_off().ok)
        self.assertEqual(run(backend, clock, .1).power, PowerState.OFF)

    def test_repeat(self):
        with tempfile.TemporaryDirectory() as folder:
            reference = None
            for units, x, y, feed in (("G20", "0.25", "0.5", "10"),
                                      ("G21", "6.35", "12.7", "254")):
                with self.subTest(units=units):
                    program = Path(folder) / "mock.ngc"
                    program.write_bytes(f"{units} G90\nG1 X{x} F{feed}\nG1 Y{y}\nM2\n".encode())
                    digest = hashlib.sha256(program.read_bytes()).digest()
                    baseline = self.rehearse(program, False)
                    self.assertEqual(self.rehearse(program, True), baseline)
                    if single_block:
                        self.single_block_recovery(program)
                    if fault:
                        self.fault_recovery(program, units, x, y, feed)
                    if restart:
                        trace = self.process_pair(program, digest)
                        if reference is not None:
                            for first, second in zip(reference, trace, strict=True):
                                self.assertEqual(first[0], second[0])
                                for a, b in zip(first[1:], second[1:], strict=True):
                                    self.assertAlmostEqual(a, b, places=8)
                        reference = trace
                    self.assertEqual(hashlib.sha256(program.read_bytes()).digest(), digest)
        if log_path and len(recorded) == 2:
            with log_path.open("x", encoding="utf8", newline="\n") as stream:
                json.dump(recorded, stream, indent=2)
                stream.write("\n")


def check_path(samples):
    """Validate both legs independently of the baseline trace."""
    last_x = last_y = 0.0
    interior_x = interior_y = False
    for _, x, y, z in samples:
        if not (last_x <= x <= 0.25 + 1e-8 and last_y <= y <= 0.5 + 1e-8
                and abs(z) <= 1e-8 and (y <= 1e-8 or abs(x - 0.25) <= 1e-8)):
            raise ValueError(f"unexpected path at {(x, y, z)}")
        interior_x |= 0.01 < x < 0.24
        interior_y |= 0.01 < y < 0.49
        last_x, last_y = x, y
    if not (interior_x and interior_y and abs(last_y - 0.5) <= 1e-8):
        raise ValueError("missing leg or incomplete path")


if __name__ == "__main__":
    gui = str(Path(sys.argv.pop(1)).resolve())
    sys.path.insert(0, gui)
    restart = "--restart" in sys.argv
    if restart:
        sys.argv.remove("--restart")
    single_block = "--single-block" in sys.argv
    if single_block:
        sys.argv.remove("--single-block")
    log_path = None
    recorded = {}
    if "--panel-log" in sys.argv:
        index = sys.argv.index("--panel-log")
        log_path = Path(sys.argv[index + 1])
        del sys.argv[index:index + 2]
        single_block = True
    fault = "--fault" in sys.argv
    if fault:
        sys.argv.remove("--fault")
    from machine.cycle import ProgramState
    from machine.interface import PowerState
    from machine.mock_backend import MockBackend
    from tests.conftest import FakeClock, ready, run

    if len(sys.argv) == 3 and sys.argv[1] == "--trace":
        print(json.dumps(Shift().trace(Path(sys.argv[2])), allow_nan=False))
    else:
        unittest.main()
