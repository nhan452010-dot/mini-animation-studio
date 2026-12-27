"""Engine and blows of the race, computed from nothing (the music is in metal.py, the voices in voices.py, mix.py lays them together).

Engine: four cylinders fire one after the other into two pipes; the speed of the crank follows the story."""

import numpy as np
from scipy.signal import butter, sosfilt
from timing import END, START, at

R = 44100
N = int(END * R)
rng = np.random.default_rng(7)
T = np.arange(N) / R


def band(x, lo=None, hi=None, order=2):
    if lo and hi:
        return sosfilt(butter(order, [lo, hi], "band", fs=R, output="sos"), x)
    return sosfilt(butter(order, lo or hi, "high" if lo else "low", fs=R, output="sos"), x)


def put(track, x, t, gain=1.0):
    i = int(round(t * R))
    if i < 0:
        x, i = x[-i:], 0
    x = x[: max(0, len(track) - i)]
    track[i : i + len(x)] += x * gain


def env(n, attack, decay):
    t = np.arange(n) / R
    return np.minimum(t / max(attack, 1e-4), 1) * np.exp(-t / decay)


hz = lambda m: 440 * 2 ** ((m - 69) / 12)


# ---------------------------------------------------------------- drums
def feast_drum(pitch=1.0, hard=1.0):
    """Trống hội: a big skin on a barrel."""
    t = np.arange(int(0.9 * R)) / R
    x = 0
    for k, (f, a, d) in enumerate(((68, 1.0, 0.30), (109, 0.7, 0.20), (146, 0.45, 0.15), (187, 0.3, 0.11), (255, 0.2, 0.07))):
        x = x + a * np.sin(2 * np.pi * f * pitch * (t + 0.006 * np.exp(-t / 0.03)) + k) * np.exp(-t / d)
    skin = band(rng.normal(0, 1, len(t)), 180, 1600) * np.exp(-t / 0.028) * 1.6
    return np.tanh(1.5 * hard * (x + skin)) * 0.9


def clap():
    t = np.arange(int(0.25 * R)) / R
    e = sum(np.where(t > d, np.exp(-(t - d) / 0.010), 0) for d in (0, 0.011, 0.022)) + np.where(t > 0.03, np.exp(-(t - 0.03) / 0.075), 0) * 0.8
    return band(rng.normal(0, 1, len(t)), 900, 5200) * e * 1.3


# ---------------------------------------------------------------- engine
def engine():
    key = [  # shot, second in it, turns a minute, loudness, load
        ("1a", 0, 7600, 0.75, 1), ("1b", 1.58, 7900, 0.75, 1), ("2", 0, 900, 0.0, 0), ("3c", 0, 900, 0.0, 0),
        ("3c", 0.14, 700, 0.0, 0), ("3c", 0.15, 1300, 0.6, 1), ("3c", 0.32, 700, 0.5, 0.3), ("3c", 0.33, 700, 0.0, 0), ("3c", 0.64, 700, 0.0, 0), ("3c", 0.65, 1700, 0.7, 1), ("3c", 0.92, 700, 0.5, 0.3), ("3c", 0.93, 700, 0.0, 0),
        ("3c", 1.29, 700, 0.0, 0), ("3c", 1.3, 1900, 0.8, 1), ("3c", 1.5, 3000, 0.9, 1), ("3c", 1.6, 8200, 1.0, 1), ("3c", 3.1, 8600, 0.9, 1),
        ("4", 0, 1700, 0.42, 0.2), ("4", 1, 1500, 0.40, 0.2), ("4", 2.2, 1550, 0.40, 0.2), ("4", 3.4, 1600, 0.42, 0.2), ("4", 3.6, 4200, 0.6, 1), ("4", 3.95, 2000, 0.45, 0.2), ("4", 4.2, 5200, 0.7, 1), ("4", 4.55, 2600, 0.5, 0.2),
        ("5", 0, 4500, 0.8, 1), ("5", 1.2, 7600, 0.72, 1), ("5", 3.6, 7700, 0.70, 1), ("5", 3.8, 6800, 0.6, 0.5), ("5", 4.4, 8800, 0.9, 1),
        ("6a", 0, 8700, 0.55, 1), ("6a", 1.4, 8800, 1.15, 1), ("6b", 0.2, 8000, 1.2, 1), ("6b", 1.55, 7500, 0.5, 1),
        ("7a", 0, 8600, 0.9, 1), ("7a", 0.8, 6000, 0.8, 0.3), ("7a", 1.6, 7000, 0.9, 1), ("7b", 0, 8300, 0.9, 1), ("7b", 0.7, 6300, 0.75, 0.3), ("7b", 2.2, 8800, 0.9, 1),
        ("8", 0, 8000, 0.7, 1), ("8", 0.3, 2400, 0.42, 0.6), ("8", 4, 2300, 0.42, 0.6), ("9", 0, 8200, 0.9, 1), ("10", 0, 8600, 0.85, 1), ("10", 4.4, 8900, 0.85, 1), ("10", 4.75, 9000, 0.7, 1),
        ("11", 0, 900, 0.0, 0), ("12", 4.2, 900, 0.0, 0), ("12", 4.25, 1500, 0.8, 1), ("12", 4.55, 2400, 0.8, 1), ("12", 4.8, 1800, 0.7, 0.4), ("12", 5.6, 7600, 1.0, 1),
    ]  # fmt: skip
    k = np.array([(at(n, d), *more) for n, d, *more in key], float)
    rpm = np.interp(T, k[:, 0], k[:, 1])
    rpm *= 1 + 0.010 * band(rng.normal(0, 1, N), None, 9) * 40 / 3
    gain, load = np.interp(T, k[:, 0], k[:, 2]), np.interp(T, k[:, 0], k[:, 3])
    fire = np.cumsum(rpm / 60 * 2) / R  # four strokes, four cylinders: two shots a turn
    cyl = np.floor(fire).astype(int) % 4
    u = fire % 1.0
    each = np.array([1.0, 0.82, 1.12, 0.74])[cyl]
    chance = rng.normal(1, 0.10, int(fire[-1]) + 2)[np.floor(fire).astype(int)]
    period = 60 / rpm / 2
    pulse = (np.exp(-u * period / 0.0016) - 0.8 * np.exp(-u * period / 0.0042)) * each * chance
    crack = rng.normal(0, 1, N) * np.exp(-u * period / 0.0022) * each * (0.35 + 0.65 * load)
    x = 2.6 * pulse + 0.55 * crack
    # the pipes ring
    y = 0.55 * x
    for f, q, a in ((95, 1.6, 0.9), (190, 2.2, 1.0), (410, 2.5, 0.85), (780, 3.0, 0.55), (1450, 2.5, 0.38), (2600, 2.0, 0.22)):
        y = y + a * band(x, f * (1 - 0.5 / q), f * (1 + 0.5 / q))
    howl = sum(np.sin(2 * np.pi * fire * h + p) * a for h, p, a in ((0.5, 0.3, 0.35), (1, 0, 1.0), (2, 1.1, 0.45), (3, 0.4, 0.22)))
    intake = band(howl, 160, 2400) * np.clip((rpm - 4200) / 3500, 0, 1) * load
    y = np.tanh(1.5 * y + 0.55 * intake)
    # overrun: the pipes spit when she lets go
    spit = np.zeros(N)
    for t in (at("4", 4.05), at("4", 4.12), at("7a", 0.75), at("7a", 0.88), at("7a", 1.06), at("7b", 0.65), at("7b", 0.8), at("7b", 0.92), at("10", 4.78)):
        n = int(0.12 * R)
        put(spit, np.tanh(3 * band(rng.normal(0, 1, n), 120, 2600) * env(n, 0.0008, 0.018)), t, 0.8)
    y = (y + spit) * gain
    y = band(y, 45)
    # slow motion: deeper
    pan = np.interp(T, [0, at("6a", 0), at("6a", 1.2), at("6b", 0), at("6b", 0.01), at("6b", 1.5), at("7a", 0), END], [0, 0.5, 0.2, -0.5, 0.0, -0.8, 0, 0])
    return np.stack([y * np.sqrt((1 - pan) / 2), y * np.sqrt((1 + pan) / 2)], 1) * 1.1


# ---------------------------------------------------------------- blows, water, crickets
def hits():
    x = np.zeros(N + R * 2)

    def whoosh(t, d=0.5, g=0.6, lo=400, hi=3500):
        n = int(d * R)
        u = np.arange(n) / n
        put(x, band(rng.normal(0, 1, n), lo, hi) * np.sin(np.pi * u) ** 2 * (0.4 + u), t - d * 0.55, g)

    def thud(t, g=1.0):
        put(x, np.tanh(2 * feast_drum(0.62, 1.4)), t, 0.55 * g)
        n = int(0.25 * R)
        put(x, band(rng.normal(0, 1, n), 1500, 7000) * env(n, 0.0005, 0.05), t, 0.5 * g)

    def clang(t, g=0.5):
        n = int(1.0 * R)
        q = np.arange(n) / R
        put(
            x,
            sum(
                np.sin(2 * np.pi * f * q + f) * np.exp(-q / d) * a
                for f, d, a in ((523, 0.35, 0.8), (1187, 0.25, 0.7), (1893, 0.18, 0.6), (2911, 0.12, 0.5), (4210, 0.07, 0.4))
            ),
            t,
            g * 0.45,
        )

    def water(t, d, g=0.6):
        n = int(d * R)
        u = np.arange(n) / n
        wave = band(rng.normal(0, 1, n), 500, 7000) * (np.minimum(u / 0.12, 1) * (1 - u) ** 1.2) * (1 + 0.5 * band(rng.normal(0, 1, n), None, 14) * 25)
        put(x, wave, t, g)

    def cord(t, g=0.6):
        n = int(0.32 * R)
        u = np.arange(n) / n
        click = (np.sin(2 * np.pi * np.cumsum(30 + 90 * np.sin(np.pi * u)) / R) > 0.7).astype(float)
        put(x, band(click * rng.normal(0.6, 0.4, n) + 0.2 * rng.normal(0, 1, n), 500, 5000) * np.sin(np.pi * u) ** 0.5, t, g)

    for t in (at("1b", 0), at("5", 0), at("5", 2.2), at("6a", 0), at("6b", 0), at("7a", 0), at("7b", 0), at("9", 0), at("10", 0)):
        whoosh(t)
    thud(at("3b", 0.1), 0.6), whoosh(at("3b", 0.6), 0.8, 0.8, 200, 2000), clang(at("3b", 1), 0.5), thud(at("3b", 1.2), 0.8)
    thud(at("3b", 2.8), 1.2), clang(at("3b", 2.8), 0.8)
    cord(at("3c", 0.06), 0.6), cord(at("3c", 0.56), 0.7), cord(at("3c", 1.20), 1.0)
    water(at("6a", 0.8), 1.6, 0.35), water(at("6b", 0.2), 1.9, 0.75), water(at("7a", 0.1), 2.2, 0.45)
    thud(at("9", 1.6), 0.9), whoosh(at("9", 1.6), 0.35, 0.9, 200, 1500)
    for t in np.arange(START["10"], START["10"] + 4.4, 0.045):  # the crowd claps
        put(x, clap(), t + rng.uniform(0, 0.04), 0.05 + 0.05 * rng.uniform())
    # crickets of the kitchen; the lid; a drop from his hair
    n = int(6.4 * R)
    q = np.arange(n) / R
    chirp = np.sin(2 * np.pi * 4350 * q) * (np.sin(2 * np.pi * 31 * q) > 0) * ((q % 1.15) < 0.42)
    put(x, band(chirp, 3000, 6000) * np.minimum(1, np.minimum(q / 0.05, (6.4 - q) / 0.3)), at("11", 0.15), 0.16)
    put(x, band(chirp, 3000, 6000)[: int(4.0 * R)], at("12", 1.5), 0.12)
    clang(at("11", 1.2), 0.35)
    for t in (at("11", 2.9), at("11", 5.4), at("12", 3.2)):
        m = int(0.12 * R)
        w = np.arange(m) / R
        put(x, np.sin(2 * np.pi * np.cumsum(700 + 900 * w / 0.12) / R) * np.exp(-w / 0.03), t, 0.45)
    cord(at("12", 4.05), 0.7)
    return np.stack([x, np.roll(x, 180)], 1)[:N]
