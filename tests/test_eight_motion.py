# SPDX-License-Identifier: GPL-2.0-only
"""Phantom IMU clock transitions, independent of the host's USB devices."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools/control_center'))
import eight_motion as imu


def report(tick):
    data = bytearray(64)
    data[:2] = b'\x12\x01'
    struct.pack_into('<Hx6h', data, 10, tick & 65535, 3276, 0, 0, 0, 8192, 0)
    return bytes(data)


class PhantomClock(unittest.TestCase):
    def test_confirmed_8k_across_queued_reads_and_timer_wrap(self):
        for kind, step, count in (('wired', 952, 16), ('receiver', 1904, 8)):
            motion = imu.Motion()
            motion.confirm_rate(8000, kind)
            stamps = []
            for batch in range(80):
                now = 2. + batch * .032
                for n in range(count):
                    motion.push(report(65000 + (n + batch * count) * step), now)
                block = motion.take(now)
                self.assertEqual(block['motionReset'], batch == 0)
                self.assertEqual(len(block['motion']), count)
                for stamp, gyro in block['motion']:
                    stamps.append(stamp)
                    self.assertLessEqual(stamp, now)
                    self.assertEqual(gyro, (3276 * imu.DPS, 0., 0.))
            for a, b in zip(stamps, stamps[1:]):
                self.assertAlmostEqual(b - a, .032 / count)

    def test_rate_alone_and_ticks_alone_do_not_change_timebase(self):
        for rate, link, delta in ((None, 'wired', 952), (4000, 'receiver', 1904),
                                  (8000, 'receiver', 1728), (8000, 'wired', 864),
                                  (8000, 'receiver', 952), (8000, 'wired', 1904)):
            motion = imu.Motion()
            motion.confirm_rate(rate, link)
            for tick in (0, delta):
                motion.push(report(tick), 2.)
            first, last = motion.take(2.)['motion']
            self.assertAlmostEqual(last[0] - first[0], delta / 216000.)

    def test_same_usb_lifetime_rate_change_and_lost_confirmation(self):
        motion = imu.Motion()
        for rate, delta, expected in ((4000, 864, .004), (8000, 952, .002),
                                      (4000, 864, .004), (8000, 952, .002),
                                      (None, 952, 952 / 216000.)):
            motion.confirm_rate(rate, 'wired')
            self.assertEqual(motion.take(1.), {})
            motion.push(report(0), 2.)
            motion.push(report(delta), 2.)
            motion.push(report(delta), 2.)  # A duplicate cannot refresh input.
            block = motion.take(2.)
            self.assertTrue(block['motionReset'])
            first, last = block['motion']
            self.assertAlmostEqual(last[0] - first[0], expected)
            motion.push(report(2 * delta), 2.01)
        self.assertEqual(motion.take(2.22), {})

    def test_one_extra_sample_on_the_display_boundary(self):
        for kind, step, count in (('wired', 952, 17), ('receiver', 1904, 9)):
            motion = imu.Motion()
            motion.confirm_rate(8000, kind)
            motion.push(report(0), 1.)
            motion.take(1.)
            for n in range(1, count + 1):
                motion.push(report(n * step + (n == count)), 1.032)
            stamps = [s for s, _ in motion.take(1.032)['motion']]
            self.assertEqual(len(stamps), count)
            self.assertTrue(all(a < b for a,b in zip([1.] + stamps, stamps)))
            self.assertLessEqual(stamps[-1], 1.032)
            self.assertAlmostEqual(stamps[-1], 1.032)
            self.assertNotIn('motion', motion.take(1.032))

    def test_radio_jitter_and_loss_do_not_create_frames(self):
        motion = imu.Motion()
        motion.confirm_rate(8000, 'receiver')
        motion.push(report(0), 2.)
        motion.push(report(1865), 2.)
        motion.push(report(1865 + 1943), 2.)
        frames = motion.take(2.)['motion']
        self.assertEqual(len(frames), 3)
        self.assertAlmostEqual(frames[2][0] - frames[0][0], .008)
        motion.push(report(7616), 2.008)
        sample = motion.take(2.008)
        self.assertTrue(sample['motionReset'])
        self.assertEqual(len(sample['motion']), 1)


if __name__ == '__main__':
    unittest.main()
