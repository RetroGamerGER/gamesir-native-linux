# SPDX-License-Identifier: GPL-2.0-only
"""8K HID motion, measured on the two Phantom Blade Zero links.

On the other six editions the same wire format and units are experimental.
The session checks the explicit PID, firmware and USB layout before use.
This decoder is display-only. The driver receives its own reports. Never
synthesize movement from sticks or the profile's aim-assist setting.
"""
from collections import deque
import struct

# bcdDevice on the measured controller and on its receiver, respectively.
REVISIONS = {'0927': frozenset(('0229', '0242')), '0928': frozenset(('0137', '0142'))}
CLOCK = 216000.0
FAST_CLOCK = 476000.0
# Tick intervals in the 8,000 Hz windows (2 ms wired, 4 ms wireless).
# Keep these bands separate from the ordinary ~864 / ~1728 intervals.
_FAST_STEPS = {'wired': range(928, 977), 'receiver': range(1840, 1969)}
DPS = 2000.0 / 32768
MAX_AGE = .20


def unpack(report):
    """Return tick, body rates (deg/s) and acceleration (g), in SDL axes."""
    if (len(report) != 64 or report[0] != 0x12 or not any(report[1:5])
            or report[12] or report[25] or not any(report[19:25])):
        return None
    clock, x, y, z, ax, ay, az = struct.unpack_from('<Hx6h', report, 10)
    return clock, (x * DPS, y * DPS, z * DPS), (ax / 8192., ay / 8192., az / 8192.)


class Motion:
    """One HID session. Reconstruct sample spacing within a queued read."""
    def __init__(self):
        self.pending = deque(maxlen=64)
        self._fast_steps = ()
        self.reset()

    def confirm_rate(self, hz, kind):
        """Only arm the faster clock after reading the active Phantom profile."""
        steps = _FAST_STEPS.get(kind, ()) if hz == 8000 else ()
        if self._fast_steps != steps:
            self.reset()  # A 4000 <-> 8000 change can keep the USB address.
            self._fast_steps = steps

    def reset(self):
        self.pending.clear()
        self.tick = self.last = self.stamp = None
        self.recent = {}
        self.discontinuity = True

    def push(self, report, stamp):
        sample = unpack(report)
        if not sample:
            self.reset()
            return
        tick, gyro, accel = sample
        if self.last is not None and (stamp < self.last or stamp - self.last > MAX_AGE):
            self.reset()
        delta = (tick - self.tick) & 0xffff if self.tick is not None else None
        if delta == 0:
            return
        # A profile value alone does not establish a different clock. Require
        # the matching tick distance as well, even across a 16-bit wrap.
        # Never stretch a missed interval into a long rotation.
        if delta is not None and not 400 <= delta <= 2400:
            self.pending.clear()
            self.stamp = None
            self.discontinuity = True
            delta = None
        self.tick, self.last = tick, stamp
        clock = FAST_CLOCK if delta in self._fast_steps else CLOCK
        self.pending.append((0. if delta is None else delta / clock, gyro, accel))

    def take(self, now):
        if self.last is None or now - self.last > MAX_AGE:
            self.reset()
            return {}
        if not self.pending:
            return dict(self.recent)
        # A hidraw read can return several queued reports in microseconds.
        # Work backwards from the last read. A small allowance for scheduler
        # jitter keeps the reconstructed times monotonic across reads.
        frames = list(self.pending)
        self.pending.clear()
        span = sum(f[0] for f in frames[1:])
        start = self.last - span
        if self.stamp is not None and frames[0][0]:
            expected = self.stamp + frames[0][0]
            if abs(expected - start) < .025:
                start = min(expected, start)
        scale = 1.
        if self.stamp is not None and start <= self.stamp:
            start = self.last - span
            # At 8 kHz the USB queue can contain one extra sample on the
            # boundary of a display interval. Only absorb sub-millisecond
            # overlap over a full batch. Never move a frame past its read.
            if (self._fast_steps and 0 <= self.stamp - start < .00025
                    and span >= .016 and frames[0][0] > 0):
                scale = (self.last - self.stamp) / (span + frames[0][0])
                start = self.stamp + frames[0][0] * scale
        motion = []
        stamp = start
        for n, (dt, rates, _) in enumerate(frames):
            if n:
                stamp += dt * scale
            current = min(stamp, self.last)
            if (self.stamp is None or current > self.stamp) and now - current <= MAX_AGE:
                motion.append((current, rates))
        if not motion:
            return {}
        self.stamp = motion[-1][0]
        self.recent = dict(gyro=list(motion[-1][1]), accel=list(frames[-1][2]))
        result = dict(self.recent, motion=motion, motionReset=self.discontinuity)
        self.discontinuity = False
        return result
