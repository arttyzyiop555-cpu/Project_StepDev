import numpy as np
import time
import threading
from collections import deque

class StepSimulator:
    def __init__(self, on_data=None, step_interval=0.5, fs=50):
        self.on_data = on_data
        self.step_interval = step_interval
        self.fs = fs
        self._running = False
        self._thread = None
        self._step_count = 0
        self._t = 0.0

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._sim_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False

    def _sim_loop(self):
        dt = 1.0 / self.fs
        while self._running:
            left_step_phase = self._step_count * np.pi
            right_step_phase = (self._step_count + 0.5) * np.pi

            left_x = 1.5 * np.sin(left_step_phase + self._t * 2 * np.pi / self.step_interval)
            left_y = 2.0 * np.cos(left_step_phase + self._t * 2 * np.pi / self.step_interval) + 0.5
            left_z = 9.81 + 1.0 * np.sin(left_step_phase + self._t * 2 * np.pi / self.step_interval)

            right_x = 1.5 * np.sin(right_step_phase + self._t * 2 * np.pi / self.step_interval)
            right_y = 2.0 * np.cos(right_step_phase + self._t * 2 * np.pi / self.step_interval) - 0.5
            right_z = 9.81 + 1.0 * np.sin(right_step_phase + self._t * 2 * np.pi / self.step_interval)

            left_noise = np.random.normal(0, 0.05, 3)
            right_noise = np.random.normal(0, 0.05, 3)

            left_accel = (left_x + left_noise[0], left_y + left_noise[1], left_z + left_noise[2])
            right_accel = (right_x + right_noise[0], right_y + right_noise[1], right_z + right_noise[2])

            class SimData:
                pass
            left_data = SimData()
            left_data.accel = left_accel
            right_data = SimData()
            right_data.accel = right_accel

            if self.on_data:
                ts = time.time()
                self.on_data('left', 0x51, left_data)
                self.on_data('right', 0x51, right_data)

            prev_step = int(self._t / self.step_interval)
            self._t += dt
            new_step = int(self._t / self.step_interval)
            if new_step > prev_step:
                self._step_count += 1

            time.sleep(dt)
