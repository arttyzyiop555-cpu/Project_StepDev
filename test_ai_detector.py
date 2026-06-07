"""Test the new AI multi-feature step detector."""
import sys
sys.path.insert(0, '.')
import numpy as np
from step_detector import StepDetector

FS = 50
DURATION = 10

print("=== DUAL-SENSOR GYRO DETECTION ===")
det = StepDetector(fs=FS)

def gen_dual(t):
    step_phase = (t % 0.5) / 0.5
    l_gyro = (200 * np.exp(-((step_phase - 0.1)**2)/0.005), 0, 0)
    r_phase = ((t + 0.25) % 0.5) / 0.5
    r_gyro = (200 * np.exp(-((r_phase - 0.1)**2)/0.005), 0, 0)
    l_acc = (np.sin(t*4)*0.1, np.cos(t*3)*0.1, 9.81 + np.sin(t*2)*0.3)
    r_acc = (np.sin(t*4+1)*0.1, np.cos(t*3+1)*0.1, 9.81 + np.sin(t*2+1)*0.3)
    return l_acc, r_acc, l_gyro, r_gyro

det.start_calibration()
for i in range(FS * DURATION):
    t = i / FS
    l_acc, r_acc, l_gyro, r_gyro = gen_dual(t)
    det.feed_calibration(l_acc, r_acc, l_gyro, r_gyro, t)
result = det.finish_calibration()
print(f"Cal: H>={result['gyro_height_min']:.0f} W<={result['gyro_width_max']} P<={result['pre_gyro_max']:.0f} step_samples={result['step_samples']}")

hits = {'left': 0, 'right': 0}
for i in range(FS * DURATION):
    t = i / FS
    l_acc, r_acc, l_gyro, r_gyro = gen_dual(t)
    ev = det.feed(l_acc, r_acc, t, l_gyro, r_gyro)
    if ev:
        hits[ev.side] += 1
        print(f"  {ev.side} @ {t:.2f}s  h={ev.magnitude:.0f}")
c = det.get_counts()
print(f"\nTotal: L={c['left']} R={c['right']} total={c['total']}")
print(f"Expected: ~10 L + ~10 R = ~20")

# --- Gyro single-sensor test ---
print("\n=== GYRO SINGLE-SENSOR MODE ===")
det2 = StepDetector(fs=FS)
det2.start_calibration()
for i in range(FS * DURATION):
    t = i / FS
    step_phase = (t % 0.5) / 0.5
    l_gyro = (200 * np.exp(-((step_phase - 0.1)**2)/0.005), 0, 0)
    r_gyro = (200 * np.exp(-((step_phase - 0.3)**2)/0.005), 0, 0)
    det2.feed_calibration((0,0,0), (0,0,0), l_gyro, r_gyro, t)
result2 = det2.finish_calibration()
print(f"Cal: H>={result2['gyro_height_min']:.0f} W<={result2['gyro_width_max']} step_samples={result2['step_samples']}")

hits2 = 0
for i in range(FS * DURATION):
    t = i / FS
    step_phase = (t % 0.5) / 0.5
    l_gyro = (200 * np.exp(-((step_phase - 0.1)**2)/0.005), 0, 0)
    r_gyro = (200 * np.exp(-((step_phase - 0.3)**2)/0.005), 0, 0)
    ev = det2.feed((0,0,0), (0,0,0), t, l_gyro, r_gyro)
    if ev:
        hits2 += 1
c2 = det2.get_counts()
print(f"Counted: {hits2} (total={c2['total']})  expected ~20")

# --- Accel-only fallback ---
print("\n=== ACCEL-ONLY FALLBACK ===")
def gen_accel(duration):
    dt = 1.0 / FS
    t = 0.0
    while t < duration:
        s = (t % 0.5) / 0.5
        l_hs = 25.0 * np.exp(-((s - 0.02)**2)/0.002)
        l_toe = 5.0 * np.exp(-((s - 0.55)**2)/0.01)
        lz = 9.81 + l_hs + l_toe + 0.3*np.sin(2*np.pi*s)
        lx = 2.0*np.sin(2*np.pi*s)
        ly = 1.5*np.cos(2*np.pi*s) + 0.3
        rs = ((t + 0.5) % 1.0) / 1.0
        r_hs = 25.0 * np.exp(-((rs - 0.02)**2)/0.002)
        r_toe = 5.0 * np.exp(-((rs - 0.55)**2)/0.01)
        rz = 9.81 + r_hs + r_toe + 0.3*np.sin(2*np.pi*rs)
        rx = 2.0*np.sin(2*np.pi*rs)
        ry = 1.5*np.cos(2*np.pi*rs) - 0.3
        noise = np.random.normal(0, 0.05, 6)
        yield (lx+noise[0], ly+noise[1], lz+noise[2]), (rx+noise[3], ry+noise[4], rz+noise[5]), t
        t += dt

data = list(gen_accel(DURATION))
det3 = StepDetector(fs=FS)
det3.start_calibration()
for l, r, t in data[:FS*DURATION//2]:
    det3.feed_calibration(l, r, None, None, t)
result3 = det3.finish_calibration()
print(f"Cal: mode={result3['mode']}, th={result3['gyro_height_min']:.2f}")

hits3 = 0
for l, r, t in data[FS*DURATION//2:]:
    ev = det3.feed(l, r, t, None, None)
    if ev:
        hits3 += 1
c3 = det3.get_counts()
print(f"Counted: {hits3} (total={c3['total']}, L={c3['left']}, R={c3['right']})  expected ~10")

