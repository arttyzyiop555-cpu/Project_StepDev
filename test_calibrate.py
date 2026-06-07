import numpy as np
from step_detector import StepDetector

fs = 50
dt = 1.0 / fs
duration = 10  

det = StepDetector(fs=fs)
det.start_calibration()

t0 = 0.0
step_interval = 1.0
step_count = 0

def gen_sample(ts):
    global step_count
    phase = step_count * np.pi
    t = ts - t0

    left_x = 1.5 * np.sin(phase + t * 2 * np.pi / step_interval)
    left_y = 2.0 * np.cos(phase + t * 2 * np.pi / step_interval) + 0.5
    left_z = 9.81 + 1.0 * np.sin(phase + t * 2 * np.pi / step_interval)

    right_x = 1.5 * np.sin(phase + np.pi + t * 2 * np.pi / step_interval)
    right_y = 2.0 * np.cos(phase + np.pi + t * 2 * np.pi / step_interval) - 0.5
    right_z = 9.81 + 1.0 * np.sin(phase + np.pi + t * 2 * np.pi / step_interval)

    left_noise = np.random.normal(0, 0.05, 3)
    right_noise = np.random.normal(0, 0.05, 3)

    left_accel = (left_x + left_noise[0], left_y + left_noise[1], left_z + left_noise[2])
    right_accel = (right_x + right_noise[0], right_y + right_noise[1], right_z + right_noise[2])

    prev_step = int(t / step_interval)
    new_step = int((t + dt) / step_interval)
    if new_step > prev_step:
        step_count += 1

    return left_accel, right_accel

for i in range(int(fs * duration)):
    ts = t0 + i * dt
    l, r = gen_sample(ts)
    det.feed_calibration(l, r, ts)

result = det.finish_calibration()
print(f"Calibration result:")
print(f"  median_height={result['median_height']:.2f}")
print(f"  median_drop={result['median_drop']:.2f}")
print(f"  median_interval={result['median_interval']:.2f}")
print(f"  drop_threshold={det.drop_threshold:.3f}")
print(f"  min_interval={det.min_interval:.3f}")
print(f"  calibrated={det.calibrated}")

np.random.seed(42)
step_count = 0
t0 = 0.0
for i in range(int(fs * duration)):
    ts = t0 + i * dt
    l, r = gen_sample(ts)
    ev = det.feed(l, r, ts)
    if ev:
        print(f"  Step: {ev.side} @ {ev.timestamp:.2f}s mag={ev.magnitude:.2f}")

c = det.get_counts()
print(f"\nTotal: {c['total']} left={c['left']} right={c['right']}")
print(f"Expected: ~{int(duration/step_interval*2)}")
