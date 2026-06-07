"""Test the hybrid gyro→accel step detector."""
import sys, numpy as np
sys.path.insert(0, '.')
from step_detector import StepDetector

FS = 50
DUR = 10

# Test 1: hybrid mode with realistic gaps
print("=== HYBRID (gyro swing + accel impact) ===")
det = StepDetector(fs=FS)
det.start_calibration()
for i in range(FS * DUR):
    t = i / FS
    phase = (t % 0.5) / 0.5
    # Gyro: swing peak at phase 0.05 (early swing)
    l_gyro = (200 * np.exp(-((phase-0.05)**2)/0.005), 0, 0)
    r_phase = ((t+0.25) % 0.5) / 0.5
    r_gyro = (200 * np.exp(-((r_phase-0.05)**2)/0.005), 0, 0)
    # Accel: heel strike at phase 0.20 (100ms after gyro peak)
    l_accel_z = 9.81 + 3.0 * np.exp(-((phase-0.20)**2)/0.003)
    r_accel_z = 9.81 + 3.0 * np.exp(-((r_phase-0.20)**2)/0.003)
    l_acc = (np.sin(t)*0.1, np.cos(t)*0.1, l_accel_z)
    r_acc = (np.sin(t+1)*0.1, np.cos(t+1)*0.1, r_accel_z)
    det.feed_calibration(l_acc, r_acc, l_gyro, r_gyro, t)
res = det.finish_calibration()
print(f"Cal: gyro_th={res['gyro_th']:.0f} accel_th={res['accel_th']:.1f} baseline={res['baseline']:.1f}")

hits = {'L': 0, 'R': 0}
for i in range(FS * DUR):
    t = i / FS
    phase = (t % 0.5) / 0.5
    l_gyro = (200 * np.exp(-((phase-0.05)**2)/0.005), 0, 0)
    r_phase = ((t+0.25) % 0.5) / 0.5
    r_gyro = (200 * np.exp(-((r_phase-0.05)**2)/0.005), 0, 0)
    l_accel_z = 9.81 + 3.0 * np.exp(-((phase-0.20)**2)/0.003)
    r_accel_z = 9.81 + 3.0 * np.exp(-((r_phase-0.20)**2)/0.003)
    l_acc = (np.sin(t)*0.1, np.cos(t)*0.1, l_accel_z)
    r_acc = (np.sin(t+1)*0.1, np.cos(t+1)*0.1, r_accel_z)
    ev = det.feed(l_acc, r_acc, t, l_gyro, r_gyro)
    if ev:
        hits[ev.side[0].upper()] += 1
c = det.get_counts()
print(f"Result: L={c['left']} R={c['right']} tot={c['total']} (expected ~20L+20R)")

# Test 2: accel-only fallback (simulator mode)
print("\n=== ACCEL-ONLY FALLBACK ===")
det2 = StepDetector(fs=FS)
det2.start_calibration()
for i in range(FS * DUR // 2):
    t = i / FS
    s = (t % 0.5) / 0.5
    lz = 9.81 + 25*np.exp(-((s-0.02)**2)/0.002) + 5*np.exp(-((s-0.55)**2)/0.01)
    rz = 9.81 + 25*np.exp(-(((t+0.5)%1.0)/1.0-0.02)**2/0.002) + 5*np.exp(-(((t+0.5)%1.0)/1.0-0.55)**2/0.01)
    l = (np.sin(t)*2, np.cos(t)*1.5+0.3, lz + np.random.normal(0,0.05))
    r = (np.sin(t)*2, np.cos(t)*1.5-0.3, rz + np.random.normal(0,0.05))
    det2.feed_calibration(l, r, None, None, t)
res2 = det2.finish_calibration()
print(f"Cal: accel_th={res2['accel_th']:.1f} baseline={res2['baseline']:.1f}")

hits2 = {'L': 0, 'R': 0}
for i in range(FS * DUR // 2, FS * DUR):
    t = i / FS
    s = (t % 0.5) / 0.5
    lz = 9.81 + 25*np.exp(-((s-0.02)**2)/0.002) + 5*np.exp(-((s-0.55)**2)/0.01)
    rz = 9.81 + 25*np.exp(-(((t+0.5)%1.0)/1.0-0.02)**2/0.002) + 5*np.exp(-(((t+0.5)%1.0)/1.0-0.55)**2/0.01)
    l = (np.sin(t)*2, np.cos(t)*1.5+0.3, lz + np.random.normal(0,0.05))
    r = (np.sin(t)*2, np.cos(t)*1.5-0.3, rz + np.random.normal(0,0.05))
    ev = det2.feed(l, r, t, None, None)
    if ev:
        hits2[ev.side[0].upper()] += 1
c2 = det2.get_counts()
print(f"Result: L={c2['left']} R={c2['right']} tot={c2['total']} (expected ~10)")
