"""P9.1 offline shift rehearsal. Uses only a trusted GUI tree's mock and fake clock."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest


class Shift(unittest.TestCase):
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

    def test_repeat(self):
        with tempfile.TemporaryDirectory() as folder:
            for units, x, y, feed in (("G20", "0.25", "0.5", "10"),
                                      ("G21", "6.35", "12.7", "254")):
                with self.subTest(units=units):
                    program = Path(folder) / "mock.ngc"
                    program.write_bytes(f"{units} G90\nG1 X{x} F{feed}\nG1 Y{y}\nM2\n".encode())
                    digest = hashlib.sha256(program.read_bytes()).digest()
                    baseline = self.rehearse(program, False)
                    self.assertEqual(self.rehearse(program, True), baseline)
                    self.assertEqual(hashlib.sha256(program.read_bytes()).digest(), digest)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv.pop(1)).resolve()))
    from machine.cycle import ProgramState
    from machine.interface import PowerState
    from machine.mock_backend import MockBackend
    from tests.conftest import FakeClock, ready, run

    unittest.main()
