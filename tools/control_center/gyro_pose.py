# SPDX-License-Identifier: GPL-2.0-only
"""Relative controller orientation for the compact gyro test. No device I/O."""
import math

from PySide6.QtGui import QQuaternion


class GyroPose:
    # Display only. The numeric readings retain the sensor's full precision.
    NOISE_DPS = 0.5
    MAX_GAP = 0.25

    def __init__(self):
        self.reset()

    def reset(self):
        self.orientation = QQuaternion()
        self.previous = None

    def feed(self, sample, stamp):
        """Integrate adjacent, monotonic snapshots of SDL body rates in degrees/s."""
        rates = sample.get('gyro')
        if (not sample.get('connected') or not isinstance(rates, (tuple, list))
                or len(rates) != 3 or not all(type(v) in (float, int) and math.isfinite(v)
                                              for v in rates)):
            self.reset()
            return []

        if stamp is None:
            # Center immediately, but never integrate an old rate across a reset.
            self.reset()
            return list(self.orientation.toRotationMatrix().data())
        identity = tuple(sample.get(k) for k in ('port', 'pid', 'instance'))
        rates = tuple(v if abs(v) > self.NOISE_DPS else 0. for v in rates)
        if self.previous is not None:
            device, then, before = self.previous
            dt = stamp - then
            if identity != device:
                self.reset()
            elif 0 < dt <= self.MAX_GAP:
                # Compose in the moving controller frame. Never extrapolate the
                # last rate over a stall or turn three independent Euler angles.
                turn = tuple((a + b) * 0.5 * dt for a, b in zip(before, rates))
                angle = math.hypot(*turn)
                if angle > 1e-6:
                    axis = (v / angle for v in turn)
                    step = QQuaternion.fromAxisAndAngle(*axis, angle)
                    self.orientation = (self.orientation * step).normalized()
        self.previous = identity, stamp, rates
        # Qt stores the rotated X, Y, Z basis vectors in consecutive columns.
        return list(self.orientation.toRotationMatrix().data())
