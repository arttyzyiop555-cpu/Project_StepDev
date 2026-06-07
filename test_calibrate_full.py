"""Test calibration + counting with test_optimize generators."""
import sys
sys.path.insert(0, '.')
import numpy as np
from step_detector import StepDetector

FS = 50
DURATION = 10

def generate_hs25():
    dt = 1.0 / FS
    t = 0.0
    data, times = [], []
    step_period = 0.5
    while t < DURATION:
        ls = (t % (step_period * 2)) / (step_period * 2)
        l_hs = 25.0 * np.exp(-((ls - 0.02)**2)/0.002)
        l_toe = 5.0 * np.exp(-((ls - 0.55)**2)/0.01)
        lz = 9.81 + l_hs + l_toe + 0.3*np.sin(2*np.pi*ls)
        lx = 2.0*np.sin(2*np.pi*ls)
        ly = 1.5*np.cos(2*np.pi*ls) + 0.3
        rs = ((t + step_period) % (step_period * 2)) / (step_period * 2)
        r_hs = 25.0 * np.exp(-((rs - 0.02)**2)/0.002)
        r_toe = 5.0 * np.exp(-((rs - 0.55)**2)/0.01)
        rz = 9.81 + r_hs + r_toe + 0.3*np.sin(2*np.pi*rs)
        rx = 2.0*np.sin(2*np.pi*rs)
        ry = 1.5*np.cos(2*np.pi*rs) - 0.3
        noise = np.random.normal(0, 0.05, 6)
        left = (lx+noise[0], ly+noise[1], lz+noise[2])
        right = (rx+noise[3], ry+noise[4], rz+noise[5])
        data.append((left, right))
        times.append(t)
        t += dt
    return data, times

data, times = generate_hs25()
total_true = int(DURATION * 2)

# Calibrate on FIRST 5 seconds
cal_len = len(data) // 2
det = StepDetector(fs=FS)
det.start_calibration()
for i in range(cal_len):
    det.feed_calibration(data[i][0], data[i][1], times[i])
result = det.finish_calibration()
print(f"Cal: height={result['median_height']:.2f} drop={result['median_drop']:.2f} interval={result['median_interval']:.2f}")
print(f"     drop_th={det.drop_threshold:.3f} min_int={det.min_interval:.3f}")

# Count on SECOND 5 seconds
for i in range(cal_len, len(data)):
    det.feed(data[i][0], data[i][1], times[i])

c = det.get_counts()
half_true = total_true // 2
print(f"Counted: {c['total']} (expected ~{half_true}) | L={c['left']} R={c['right']}")

# Compare with non-calibrated version
det2 = StepDetector(fs=FS, min_interval=det.min_interval)
for i in range(cal_len, len(data)):
    det2.feed(data[i][0], data[i][1], times[i])
c2 = det2.get_counts()
print(f"Non-cal: {c2['total']} (expected ~{half_true}) | L={c2['left']} R={c2['right']}")
