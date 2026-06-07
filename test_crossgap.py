"""Test |L-R| gyro diff step detector."""
import sys, numpy as np
sys.path.insert(0, '.')
from step_detector import StepDetector

FS = 50
print("=== |L-R| GYRO DIFF ===")

# --- Calibration + Walking ---
det = StepDetector(fs=FS, debug_callback=print)
det.start_calibration()
for i in range(FS * 10):
    t = i / FS
    phase = (t % 0.5) / 0.5
    l = (200 * np.exp(-((phase-0.05)**2)/0.005), 0, 0)
    r = (((t+0.25)%0.5)/0.5, 0, 0)
    r_gyro = (200 * np.exp(-((((t+0.25)%0.5)/0.5)-0.05)**2/0.005), 0, 0)
    det.feed_calibration((0,0,9.8), (0,0,9.8), l, r_gyro, t)
res = det.finish_calibration()
print(f"Cal: diff_th={res['diff_threshold']:.1f}")

for i in range(FS * 10):
    t = i / FS
    l = (200 * np.exp(-(((t%0.5)/0.5-0.05)**2)/0.005), 0, 0)
    r = (200 * np.exp(-((((t+0.25)%0.5)/0.5-0.05)**2)/0.005), 0, 0)
    det.feed((0,0,9.8), (0,0,9.8), t, l, r)
c = det.get_counts()
print(f"Walking 10s: L={c['left']} R={c['right']} tot={c['total']} (expected ~20L+20R)")

# --- Standing still ---
det2 = StepDetector(fs=FS)
det2.diff_threshold = 30
still = 0
for i in range(FS * 10):
    t = i / FS
    ev = det2.feed((0,0,9.8), (0,0,9.8), t, (0,0,0), (0,0,0))
    if ev: still += 1
print(f"Standing still: {still} (expected ~0)")

# --- Single leg ---
det3 = StepDetector(fs=FS)
det3.diff_threshold = 30
single = 0; sides = []
for i in range(FS * 5):
    t = i / FS
    l = (200 * np.exp(-(((t%0.5)/0.5-0.05)**2)/0.005), 0, 0)
    r = (0, 0, 0)
    ev = det3.feed((0,0,9.8), (0,0,9.8), t, l, r)
    if ev:
        single += 1; sides.append(ev.side)
print(f"Single leg (L swings): {single} L={sides.count('left')} R={sides.count('right')}")
