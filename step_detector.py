import numpy as np
from collections import deque
from dataclasses import dataclass

@dataclass
class StepEvent:
    side: str
    timestamp: float
    magnitude: float

class StepDetector:
    def __init__(self, fs=50, debug_callback=None):
        self.fs = fs
        self.debug_cb = debug_callback
        self.calibrated = False

        self.diff_threshold = 5.0
        self.min_interval = 0.2

        # Store (diff, l_mag, r_mag) tuples
        self._buf = deque(maxlen=6)
        self._last_ts = -999.0
        self._cal_diffs = []
        self._last_side = None

        self.left_steps = 0
        self.right_steps = 0
        self.total_steps = 0
        self.step_history = []

    def _mag(self, v):
        return float(np.sqrt(v[0]**2 + v[1]**2 + v[2]**2))

    def start_calibration(self):
        self._cal_diffs = []
        self.calibrated = False

    def feed_calibration(self, left_accel, right_accel, left_gyro, right_gyro, timestamp):
        has_gyro = (left_gyro is not None and right_gyro is not None and
                    (abs(left_gyro[0]) + abs(left_gyro[1]) + abs(left_gyro[2]) > 10 or
                     abs(right_gyro[0]) + abs(right_gyro[1]) + abs(right_gyro[2]) > 10))
        l = self._mag(left_gyro) if has_gyro else self._mag(left_accel)
        r = self._mag(right_gyro) if has_gyro else self._mag(right_accel)
        self._cal_diffs.append(abs(l - r))

    def finish_calibration(self):
        if self._cal_diffs and len(self._cal_diffs) >= 50:
            arr = np.array(self._cal_diffs)
            p90 = np.percentile(arr, 90)
            self.diff_threshold = max(p90 * 0.3, 10.0)
        self._buf.clear()
        self.calibrated = True
        if self.debug_cb:
            self.debug_cb(f"Cal: diff_th={self.diff_threshold:.0f}")
        return {'diff_threshold': self.diff_threshold}

    def feed(self, left_accel, right_accel, timestamp, left_gyro=None, right_gyro=None):
        has_gyro = (left_gyro is not None and right_gyro is not None and
                    (abs(left_gyro[0]) + abs(left_gyro[1]) + abs(left_gyro[2]) > 10 or
                     abs(right_gyro[0]) + abs(right_gyro[1]) + abs(right_gyro[2]) > 10))
        l = self._mag(left_gyro) if has_gyro else self._mag(left_accel)
        r = self._mag(right_gyro) if has_gyro else self._mag(right_accel)
        diff = abs(l - r)

        self._buf.append((round(diff, 4), round(l, 4), round(r, 4)))
        if len(self._buf) < 4:
            return None

        d3, l3, r3 = self._buf[-3]  # candidate peak
        d4, _, _ = self._buf[-4]
        d2, _, _ = self._buf[-2]

        if d3 >= d4 and d3 > d2 and d3 >= self.diff_threshold:
            side = 'left' if l3 > r3 else 'right'
            peak_ts = timestamp - 2 / self.fs

            # Reset if idle > 1.5s
            if peak_ts - self._last_ts > 1.5 or peak_ts - self._last_ts < -0.05:
                self._last_side = None
                self._last_ts = -999
            if side == self._last_side:
                return None
            if peak_ts - self._last_ts < self.min_interval:
                return None

            self._last_side = side
            self._last_ts = peak_ts
            self.total_steps += 1
            setattr(self, f'{side}_steps', getattr(self, f'{side}_steps') + 1)
            ev = StepEvent(side, peak_ts, d3)
            self.step_history.append(ev)
            if self.debug_cb:
                self.debug_cb(f"{side} diff={d3:.0f}")
            return ev
        return None

    def get_counts(self):
        return {'left': self.left_steps, 'right': self.right_steps, 'total': self.total_steps}

    def reset(self):
        self._buf.clear()
        self._last_ts = -999.0
        self._last_side = None
        self.left_steps = 0
        self.right_steps = 0
        self.total_steps = 0
        self.step_history.clear()
        self.diff_threshold = 5.0
        self.calibrated = False
