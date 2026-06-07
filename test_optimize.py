"""Evaluate step detector accuracy with corrected ground truth."""
import sys
sys.path.insert(0, '.')
import numpy as np
from step_detector import StepDetector

FS = 50
DURATION = 30
CADENCE = 2.0  # steps/sec

def generate():
    dt = 1.0 / FS
    t = 0.0
    total_steps = 0
    data, times = [], []
    step_period = 1.0 / CADENCE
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
        prev = int(t * CADENCE)
        t += dt
        if int(t * CADENCE) > prev:
            total_steps += 1
    return data, times, total_steps

# Also test with "gentle walking" (lower amplitude)
def generate_gentle():
    dt = 1.0 / FS
    t = 0.0
    total_steps = 0
    data, times = [], []
    step_period = 1.0 / CADENCE
    while t < DURATION:
        ls = (t % (step_period * 2)) / (step_period * 2)
        l_hs = 12.0 * np.exp(-((ls - 0.02)**2)/0.002)
        l_toe = 3.0 * np.exp(-((ls - 0.55)**2)/0.01)
        lz = 9.81 + l_hs + l_toe + 0.2*np.sin(2*np.pi*ls)
        lx = 1.0*np.sin(2*np.pi*ls)
        ly = 0.8*np.cos(2*np.pi*ls) + 0.2
        rs = ((t + step_period) % (step_period * 2)) / (step_period * 2)
        r_hs = 12.0 * np.exp(-((rs - 0.02)**2)/0.002)
        r_toe = 3.0 * np.exp(-((rs - 0.55)**2)/0.01)
        rz = 9.81 + r_hs + r_toe + 0.2*np.sin(2*np.pi*rs)
        rx = 1.0*np.sin(2*np.pi*rs)
        ry = 0.8*np.cos(2*np.pi*rs) - 0.2
        noise = np.random.normal(0, 0.03, 6)
        left = (lx+noise[0], ly+noise[1], lz+noise[2])
        right = (rx+noise[3], ry+noise[4], rz+noise[5])
        data.append((left, right))
        times.append(t)
        prev = int(t * CADENCE)
        t += dt
        if int(t * CADENCE) > prev:
            total_steps += 1
    return data, times, total_steps

MIN_INTERVALS = [0.25, 0.3, 0.35, 0.4]

def evaluate(data, times, true_steps, label):
    print(f"\n=== {label} ({DURATION}s, {true_steps} expected) ===")
    results = []
    for mi in MIN_INTERVALS:
        for _ in range(3):
            det = StepDetector(fs=FS, min_interval=mi)
            for (la, ra), ts in zip(data, times):
                det.feed(la, ra, ts)
            n = det.total_steps
            err = abs(n - true_steps) / true_steps * 100
            acc = 100 - err
            results.append((mi, n, acc, err))
    results.sort(key=lambda r: (-r[2], r[1]))
    print(f"{'min_int':>8} {'steps':>7} {'accuracy':>9} {'error':>7}")
    print("-" * 38)
    seen = set()
    for r in results:
        key = (r[0], r[1])
        if key not in seen:
            seen.add(key)
            print(f"{r[0]:>8.2f} {r[1]:>7} {r[2]:>8.1f}% {r[3]:>6.1f}%")
    best = results[0]
    print(f"Best: min_int={best[0]:.2f} => {best[1]} steps ({best[2]:.1f}%)")

if __name__ == '__main__':
    d, t, n = generate()
    evaluate(d, t, n, "Normal walking (HS=25)")

    d2, t2, n2 = generate_gentle()
    evaluate(d2, t2, n2, "Gentle walking (HS=12)")
