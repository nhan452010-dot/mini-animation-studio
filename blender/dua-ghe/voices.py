"""The voices, cut out of the recordings and laid at their places (timing.SAID). Recordings: one mono file for each character, WAV of 44100 samples."""

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from sound import N, R, band, put
from timing import HOOK_SCREAM, SAID, SCREAM, SLOW_SCREAM, at

FILES = {"MC": "mc", "Tâm": "tam", "Ngoại": "ngoai", "Bảy": "bay", "Chú Ba": "ba", "Loa": "loa"}
LOUD = {"MC": 1.0, "Tâm": 1.0, "Ngoại": 1.08, "Bảy": 1.0, "Chú Ba": 1.0, "Loa": 0.95}


def level(x, target=0.17):
    """Even loudness (of the loud parts) and a soft limiter."""
    p = np.sqrt(np.convolve(x**2, np.ones(2205) / 2205, "same"))
    x = x * target / np.sqrt((p[p > 0.25 * p.max()] ** 2).mean())
    p = np.sqrt(np.convolve(x**2, np.ones(1323) / 1323, "same")) + 1e-6
    return np.tanh(1.1 * x * np.minimum(1, (target / p)) ** 0.45)


def horn(x):
    """A tin loudspeaker on a pole beside the river, and its echo from the other bank."""
    y = band(np.tanh(5 * band(x, 480, 3300, 3)), 420, 3600)
    out = np.zeros(len(y) + R)
    for d, g in ((0, 1.0), (0.17, 0.32), (0.34, 0.16), (0.52, 0.07)):
        i = int(d * R)
        out[i : i + len(y)] += g * y
    return 0.62 * out


def voices(folder):
    """-> the track, and how loud somebody speaks at every sample (0 to 1), to make room in the music."""
    raw = {}
    for who, f in FILES.items():
        x, r = sf.read(f"{folder}/{f}.wav")
        raw[who] = level(band(x if r == R else resample_poly(x, R, r), 85))
    V, S = np.zeros(N + 2 * R), np.zeros(N + 2 * R)

    def lay(who, a, b, t, g=1.0, kind=None):
        x = raw[who][int(a * R) : int(b * R)].copy()
        n = int(0.012 * R)
        x[:n] *= np.linspace(0, 1, n)
        x[-2 * n :] *= np.linspace(1, 0, 2 * n)
        S[int(t * R) : int(t * R) + len(x)] = 1
        if who == "Loa":
            x = horn(x)
        elif kind == "cloth":  # through a pair of shorts
            x = 2.1 * band(x, None, 950)
        elif kind == "far":
            x = band(x, 350, 4200)
            x = np.concatenate([x, np.zeros(R // 3)])
            x[R // 6 :] += 0.30 * x[: -(R // 6)]
        elif kind == "still":  # alone in air that stands still
            x = np.concatenate([x, np.zeros(R)])
            dry = x.copy()
            for d, v in ((0.27, 0.34), (0.54, 0.20), (0.81, 0.11)):
                x[int(d * R) :] += v * band(dry[: len(x) - int(d * R)], 250, 2600)
        put(V, x, t, g * LOUD[who])

    for i, (shot, dt, who, text, parts, gap) in enumerate(SAID):
        x = [np.r_[raw[who][int(a * R) : int(b * R)], np.zeros(int(gap * R))] for a, b in parts]
        sf.write(f"{folder}/line{i:02d}.wav", np.concatenate(x), R)  # for the lips
        t = at(shot, dt)
        kind = "cloth" if text.startswith("Thơm") else "far" if text.startswith("Quần") else "still" if shot == "8" else None
        for a, b in parts:
            lay(who, a, b, t, 1.45 if "cũng thấy chậm" in text else 1.0, kind)
            t += b - a + gap
    shot, dt, who, (a, b) = SCREAM
    lay(who, a, b, at(shot, dt), 0.8)
    for shot, dt, who, (a, b), stretch in (SLOW_SCREAM, HOOK_SCREAM):  # the same scream, as slow and deep as the picture
        x = raw[who][int(a * R) : int(b * R)]
        x = resample_poly(x, round(100 * stretch), 100)
        n = int(0.12 * R)
        x[:n] *= np.linspace(0, 1, n)
        x[-3 * n :] *= np.linspace(1, 0, 3 * n)
        x = np.r_[x, np.zeros(R)] if shot == "6" else x
        for d, g in ((0.21, 0.35), (0.42, 0.18)):
            x[int(d * R) :] += g * x[: len(x) - int(d * R)]
        put(V, x, at(shot, dt), 0.75)
    n = int(0.10 * R)
    S = np.convolve(S[:N], np.ones(n) / n, "same")
    return V[:N], S
