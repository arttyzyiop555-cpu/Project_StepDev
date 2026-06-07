import sys, numpy as np
sys.path.insert(0, '.')
from step_detector import StepDetector

FS = 50
DUR = 10

det = StepDetector(fs=FS)
det.start_calibration()
for i in range(FS * DUR):
    t = i / FS
    phase = (t % 0.5) / 0.5
    l_gyro = (200 * np.exp(-((phase-0.1)**2)/0.005), 0, 0)
    r_phase = ((t+0.25) % 0.5) / 0.5
    r_gyro = (200 * np.exp(-((r_phase-0.1)**2)/0.005), 0, 0)
    l_acc = (np.sin(t)*0.1, np.cos(t)*0.1, 9.81 + np.sin(t*2)*0.3)
    r_acc = (np.sin(t+1)*0.1, np.cos(t+1)*0.1, 9.81 + np.sin(t*2+1)*0.3)
    det.feed_calibration(l_acc, r_acc, l_gyro, r_gyro, t)
res = det.finish_calibration()
print("Gyro cal:", res)

hits = {'L': 0, 'R': 0}
for i in range(FS * DUR):
    t = i / FS
    phase = (t % 0.5) / 0.5
    l_gyro = (200 * np.exp(-((phase-0.1)**2)/0.005), 0, 0)
    r_phase = ((t+0.25) % 0.5) / 0.5
    r_gyro = (200 * np.exp(-((r_phase-0.1)**2)/0.005), 0, 0)
    l_acc = (np.sin(t)*0.1, np.cos(t)*0.1, 9.81 + np.sin(t*2)*0.3)
    r_acc = (np.sin(t+1)*0.1, np.cos(t+1)*0.1, 9.81 + np.sin(t*2+1)*0.3)
    ev = det.feed(l_acc, r_acc, t, l_gyro, r_gyro)
    if ev:
        hits[ev.side[0].upper()] += 1
c = det.get_counts()
print(f"Gyro: L={c['left']} R={c['right']} tot={c['total']} (exp ~20L+20R)")
