from dataclasses import replace
import unittest

from panel_buffer import Transfer, WheelBuffer


class PanelBufferTest(unittest.TestCase):
    def test_rejected_transfer_never_reaches_consumer(self):
        buffer = WheelBuffer()
        good = Transfer(1, True, True, True, 0, (1, 2, 3))
        bad = replace(good, tick=2, counts=(101, -99, 500), faults_after_write=9)
        self.assertIsNone(buffer.step(good))
        self.assertEqual(buffer.step(bad), good.counts)
        recovered = replace(good, tick=3, counts=(51, 52, 53))
        self.assertIsNone(buffer.step(recovered))
        self.assertEqual(buffer.step(replace(good, tick=4)), recovered.counts)

    def test_discontinuities_and_restart(self):
        good = Transfer(1, True, True, True, 0, (4, 5, 6))
        for field in ('board_fresh', 'running_at_read', 'running_after_write'):
            buffer = WheelBuffer()
            buffer.step(good)
            result = buffer.step(replace(good, tick=2, **{field: False}))
            if field != 'running_after_write':
                self.assertIsNone(result)
            self.assertIsNone(buffer.step(replace(good, tick=3)))
        buffer = WheelBuffer()
        buffer.step(good)
        self.assertIsNone(buffer.step(replace(good, tick=5)))
        self.assertIsNone(buffer.step(replace(good, tick=5)))
        self.assertIsNone(buffer.step(replace(good, tick=6)))
