"""A concert hall, built from its walls. Early echoes come from mirror images of each section's seat, the late sound from noise that darkens as it dies."""
import numpy as np
from scipy import signal

from .library import SR

ROOM = np.array([25.0, 44.0, 17.0])                      # width, depth, height in metres
EAR = np.array([12.5, 17.0, 4.0])
SEAT = {  # metres from the left wall, from the back wall behind the listener, height
    "strings": (11.0, 27.0, 1.5), "brass": (14.5, 34.0, 2.2), "choir": (12.5, 37.5, 3.6), "solo": (12.0, 24.5, 1.7), "keys": (9.5, 29.0, 1.5), "drums": (13.5, 35.5, 2.0), "synth": (12.5, 28.0, 2.0),
}
SPEED = 343.0


def _early(seat, g):
    n = int(0.16 * SR)
    out = np.zeros((2, n))
    src = np.array(seat)
    direct = np.linalg.norm(src - EAR)
    for i in range(-2, 3):
        for j in range(-2, 3):
            for k in range(-1, 2):
                bounces = abs(i) + abs(j) + abs(k)
                if not 1 <= bounces <= 3:
                    continue
                image = np.array([w * m + (s if m % 2 == 0 else w - s) for w, m, s in zip(ROOM, (i, j, k), src)])
                away = image - EAR
                far = np.linalg.norm(away)
                at = (far - direct) / SPEED
                if at > 0.15:
                    continue
                side = away[0] / far
                gain = direct / far * 0.80 ** bounces
                for ch, sign in ((0, -1), (1, 1)):
                    a = gain * (0.72 + 0.5 * sign * side)
                    p = int((at + 0.0006 * sign * -side + g.uniform(0, 0.0007)) * SR)
                    blur = g.standard_normal(90) * np.exp(-np.arange(90) / 22)
                    blur /= np.sqrt((blur ** 2).sum())
                    out[ch, p:p + 90] += a * (0.55 * blur)[: n - p]
                    if p < n:
                        out[ch, p] += a * 0.8
    return signal.sosfilt(signal.butter(1, 6500, "lowpass", fs=SR, output="sos"), out, axis=1), direct


def _late(g, rt, seconds):
    """rt = seconds to fall by 60 dB below 250 Hz, around 1 kHz, above 4 kHz."""
    n = int(seconds * SR)
    t = np.arange(n) / SR
    out = np.zeros((2, n))
    edges = [(40, 250, rt[0], 1.0), (250, 1000, 0.5 * (rt[0] + rt[1]), 0.95), (1000, 2500, rt[1], 0.8), (2500, 5500, 0.5 * (rt[1] + rt[2]), 0.55), (5500, 12000, rt[2], 0.32)]
    for ch in range(2):
        for lo, hi, sec, a in edges:
            noise = signal.sosfilt(signal.butter(2, [lo, hi], "bandpass", fs=SR, output="sos"), g.standard_normal(n))
            noise /= np.sqrt((noise ** 2).mean())
            out[ch] += a * np.sqrt((hi - lo) / 1000) ** 0.5 * noise * np.exp(-6.91 * t / sec)
    rise = np.clip((t - 0.018) / 0.075, 0, 1) ** 1.3
    out *= rise
    return out / np.sqrt((out ** 2).sum(1).mean())


def answer(section, rt=(2.6, 2.3, 1.2), early=0.55, late=0.6):
    """Impulse response of the hall for one section, without the direct sound."""
    g = np.random.default_rng([44, sum(map(ord, section))])
    first, direct = _early(SEAT[section], g)
    first /= np.sqrt((first ** 2).sum(1).mean())
    tail = _late(np.random.default_rng(7), rt, rt[0] * 1.15)  # one room, so one tail for everybody
    tail[:, : first.shape[1]] = tail[:, : first.shape[1]] * late + early * first
    tail[:, first.shape[1]:] *= late
    return tail


def put_in(section, x, wet_db, **k):
    """Dry sound plus the hall. The track must be long enough for what rings on."""
    ir = answer(section, **k)
    n = x.shape[1]
    wet = np.stack([signal.oaconvolve(0.78 * x[c] + 0.35 * x[1 - c], ir[c])[:n] for c in range(2)])
    return x + 10 ** (wet_db / 20) * wet
