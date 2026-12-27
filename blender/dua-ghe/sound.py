"""Music and engine of the moving storyboard, computed from nothing: python sound.py OUT_FOLDER -> music.wav, engine.wav, hits.wav, mix.wav

Music: phonk at 150 beats a minute with the drums of a village feast and a plucked zither in the five tones D F G A C.
Engine: four cylinders fire one after the other into two pipes; the speed of the crank follows the story."""

import sys
import numpy as np
import soundfile as sf
from scipy.signal import butter, lfilter, sosfilt, sosfiltfilt
from timing import BEAT, END, START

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


# ---------------------------------------------------------------- instruments
def kick():
    t = np.arange(int(0.34 * R)) / R
    f = 46 + 150 * np.exp(-t / 0.022) + 40 * np.exp(-t / 0.09)
    x = np.sin(2 * np.pi * np.cumsum(f) / R) * np.exp(-t / 0.15)
    return np.tanh(2.6 * x + 0.25 * band(rng.normal(0, 1, len(t)), 2500) * np.exp(-t / 0.004))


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


def hat(d=0.03):
    n = int(0.2 * R)
    return band(rng.normal(0, 1, n), 7500) * env(n, 0.001, d)


def cowbell(m, d=0.22):
    """The bell of the phonk: two squares a fifth and a bit apart, driven hard."""
    t = np.arange(int(0.42 * R)) / R
    f = hz(m)
    x = np.sign(np.sin(2 * np.pi * f * t)) + 0.8 * np.sign(np.sin(2 * np.pi * f * 1.504 * t))
    return np.tanh(1.8 * band(x, 420, 4600)) * env(len(t), 0.001, d) * 0.55


def zither(m, d=1.3, bend=0.0, hard=0.5):
    """Đàn tranh: a plucked steel string (Karplus-Strong), the left hand bends it after the stroke."""
    f = hz(m)
    n, p = int(d * R), int(R / f)
    b = rng.uniform(-1, 1, p)
    b = np.convolve(b, np.ones(3) / 3, "same") * (1 - hard) + b * hard
    x = np.zeros(n)
    x[:p] = b
    a = np.zeros(p + 2)
    a[0], a[p], a[p + 1] = 1, -0.4985, -0.4985
    x = lfilter([1.0], a, x)
    t = np.arange(n) / R
    wob = bend * np.clip((t - 0.10) / 0.10, 0, 1) * np.sin(2 * np.pi * 5.5 * np.clip(t - 0.10, 0, 9)) * np.exp(-t / 0.7)
    warp = np.cumsum(2 ** (wob / 12)) - 1
    x = np.interp(warp, np.arange(n), x)
    return band(x, 220) * env(n, 0.0005, d * 0.35) * 0.9


def bass(m, d, drive=4.0):
    n = int(d * R)
    t = np.arange(n) / R
    f = hz(m)
    x = np.sin(2 * np.pi * f * t + 1.2 * np.sin(2 * np.pi * f * t)) + 0.35 * (2 * ((f * 1.005 * t) % 1) - 1)
    return band(np.tanh(drive * x), None, 1500) * np.minimum(1, np.minimum(t / 0.004, (d - t) / 0.02)) * 0.55


def brass(ms, d):
    n = int(d * R)
    t = np.arange(n) / R
    x = sum((2 * ((hz(m) * k * t + rng.uniform()) % 1) - 1) for m in ms for k in (0.995, 1.0, 1.006))
    x = band(x / len(ms), None, 2600) * np.minimum(1, t / 0.012) * np.exp(-t / (d * 0.7))
    return np.tanh(1.6 * x) * 0.5


# ---------------------------------------------------------------- music
def music():
    L = {k: np.zeros(N + R * 2) for k in ("drums", "low", "bell", "string", "brass", "fx")}
    K, C, H, O = kick(), clap(), hat(), hat(0.09)
    big, small = feast_drum(), feast_drum(1.55, 0.8)
    rim = band(small, 500) * 0.8
    riff = [62, None, 62, 65, None, 67, 65, 62, 69, None, 67, 65, 67, None, 60, 62]  # sixteen eighths
    high = [74, None, 72, 74, 77, None, 74, 72, 69, None, 72, 69, 67, 69, 65, 67]
    roots = (38, 38, 41, 36)

    def drive(a, b, level=1.0, lead=True, tune=riff, kicks=True, upper=False):
        """The full machine from second a to b."""
        n = int(round((b - a) / (BEAT / 2)))
        for i in range(n):  # eighths
            t = a + i * BEAT / 2
            bar = int(i // 8)
            if i % 2 == 0 and kicks:
                put(L["drums"], K, t, 0.95 * level)
            if i % 4 == 2:
                put(L["drums"], C, t, 0.55 * level)
            put(L["drums"], O if i % 2 else H, t, (0.22 if i % 2 else 0.12) * level)
            for s, g in ((0.5, 0.10), (0.0, 0.0)):
                if g:
                    put(L["drums"], H, t + s * BEAT / 2, g * level)
            if i % 8 in (0, 3, 6):
                put(L["drums"], big, t, 0.62 * level)
            if i % 8 in (5, 7):
                put(L["drums"], small, t, 0.42 * level)
            root = roots[bar % 4]
            if i % 2:
                put(L["low"], bass(root, BEAT / 2 * 0.95), t, 0.75 * level)
            else:
                put(L["low"], bass(root - 0, BEAT / 4), t + BEAT / 4 * 1.0, 0.40 * level)
            m = tune[i % 16]
            if lead and m:
                put(L["bell"], cowbell(m), t, 0.50 * level)
                put(L["string"], zither(m + 12, 0.9, 0.3), t, 0.50 * level)
            if upper and high[i % 16]:
                put(L["string"], zither(high[i % 16] + 5 - 5, 0.8, 0.4, 0.8), t + BEAT / 4, 0.55 * level)

    def roll(a, b, g0=0.2, g1=0.9):
        t = a
        while t < b - 0.02:
            u = (t - a) / (b - a)
            put(L["drums"], small if u < 0.6 else big, t, g0 + (g1 - g0) * u)
            t += BEAT / (2 if u < 0.35 else 4 if u < 0.75 else 6)

    def riser(a, b, g=0.5):
        n = int((b - a) * R)
        u = np.arange(n) / n
        x = rng.normal(0, 1, n)
        x = band(x, 1200) * u**2 + np.sin(2 * np.pi * np.cumsum(200 + 1400 * u**2) / R) * 0.25 * u**2
        put(L["fx"], x, a, g)

    def glide(t, g=0.6, up=True):
        """The hand runs over all strings of the zither."""
        scale = [50, 53, 55, 57, 60, 62, 65, 67, 69, 72, 74, 77, 79, 81, 84]
        for i, m in enumerate(scale if up else scale[::-1]):
            put(L["string"], zither(m, 1.0, 0, 0.8), t + i * 0.028, g * 0.6)

    s = START
    drive(0.0, s["2"], 0.95)
    for t, m, b in (
        (3.2, 74, 0.6),
        (3.7, 72, 0.3),
        (4.0, 69, 0.8),
        (4.8, 67, 0.3),
        (5.2, 65, 0.3),
        (5.6, 67, 0.9),
        (6.4, 62, 0.4),
        (6.8, 60, 0.3),
        (7.2, 62, 1.0),
    ):
        put(L["string"], zither(m, 1.8, b), t, 1.7)  # calm on the river
    for t in (3.2, 4.8, 6.4):
        put(L["string"], zither(50, 2.0), t, 1.3)
        put(L["drums"], rim, t + 0.8, 0.15)
    put(L["brass"], brass((38, 50, 56), 0.7), s["3a"], 0.8)  # her thought strikes
    put(L["drums"], big, s["3a"], 1.0)
    roll(s["3b"], s["3c"] - 0.4)
    riser(s["3b"], s["3c"] - 0.4)
    for t in (12.4,):
        put(L["drums"], big, t, 1.1), put(L["brass"], brass((38, 45, 50), 0.35), t, 0.8)
    roll(s["3c"] + 0.8, 14.4, 0.4, 0.9)  # she pulls; then all falls in
    glide(14.12, 0.8)
    drive(14.4, s["4"], 1.0)
    drive(s["4"], s["5"], 0.62, lead=False)
    for k in range(3):
        put(L["string"], zither(62 + (0, 3, 5)[k], 1.2, 0.6), s["4"] + 0.4 + 1.6 * k, 0.55)
    riser(19.2, s["5"], 0.4), glide(20.42, 0.7)
    drive(s["5"], s["6a"], 1.0)
    drive(s["6a"], s["7a"], 1.0, upper=True)
    for t in (s["6a"], s["6b"], s["7a"], s["7b"]):
        put(L["brass"], brass((50, 57, 62, 65), 0.6), t, 0.75), put(L["drums"], big, t, 0.6)
    drive(s["7a"], s["8"] - 0.4, 1.0, tune=high, upper=True)
    glide(s["8"] - 0.4, 0.8, False)
    for i, t in enumerate(np.arange(s["8"], s["9"] - 0.8, BEAT * 2)):  # slow motion: a heart and a few strings
        put(L["drums"], band(K, None, 160), t, 0.9), put(L["drums"], band(K, None, 160), t + 0.22, 0.55)
        put(L["string"], zither((74, 72, 69, 67, 65)[i % 5], 2.0, 1.0), t + 0.4, 0.6)
    roll(s["9"] - 0.8, s["9"], 0.3, 0.9)
    drive(s["9"], 40.0, 1.0, upper=True)
    drive(40.0, 41.6, 0.9)  # under the cloth: muffled below
    drive(41.6, s["10"], 1.0, upper=True)
    glide(s["10"] - 0.4, 0.9)
    drive(s["10"], s["11"], 1.0, tune=high, upper=True)
    for i, t in enumerate(np.arange(s["10"], s["11"] - 0.1, BEAT * 4)):
        put(L["brass"], brass(((50, 57, 62, 65), (53, 60, 65, 69), (48, 55, 60, 67))[i % 3], 1.3), t, 0.85)
    put(L["string"], zither(62, 2.2, 1.2), 52.9, 1.2)
    put(L["brass"], brass((38, 50, 56), 0.7), 55.2, 0.55), put(L["drums"], big, 55.2, 0.8)
    roll(58.8, 60.0, 0.3, 0.9)
    # the kick makes room for itself
    duck = np.ones(N + R * 2)
    for a, b in ((0, 3.2), (14.4, 33.2), (38.4, 48.0)):
        for t in np.arange(a, b - 0.01, BEAT):
            i = int(t * R)
            w = np.linspace(0, 1, int(0.2 * R)) ** 0.7
            duck[i : i + len(w)] = np.minimum(duck[i : i + len(w)], 0.25 + 0.75 * w)
    low, bell, string, br = L["low"] * duck, L["bell"] * (0.4 + 0.6 * duck), L["string"], L["brass"] * (0.4 + 0.6 * duck)

    def echo(x, d, g, n=4):
        y = x.copy()
        for k in range(1, n + 1):
            y[int(d * k * R) :] += x[: len(x) - int(d * k * R)] * g**k
        return y

    left = L["drums"] + low + 0.8 * bell + 0.9 * echo(string, 0.3, 0.32) + br + L["fx"]
    right = L["drums"] + low + 0.8 * np.roll(bell, 260) + 0.9 * echo(string, 0.2, 0.32) + np.roll(br, 400) + np.roll(L["fx"], 500)
    y = np.stack([left, right], 1)[:N]
    muffled = sosfiltfilt(butter(2, 420, "low", fs=R, output="sos"), y, axis=0) * 1.5
    w = (np.clip((T - 40.0) / 0.03, 0, 1) * np.clip((41.6 - T) / 0.08, 0, 1))[:, None]
    y = y * (1 - w) + muffled * w
    hush = np.ones(N)
    hush[(T > 48.0) & (T < 52.8)] = 0
    for a, b in ((8.0, 9.6),):
        pass
    return np.tanh(0.62 * y * hush[:, None]) * 0.92


# ---------------------------------------------------------------- the engine
def engine():
    key = [  # second, turns a minute, loudness, load
        (0.0, 7600, 0.75, 1), (3.18, 7900, 0.75, 1), (3.2, 900, 0.0, 0), (12.8, 900, 0.0, 0),
        (13.18, 700, 0.0, 0), (13.2, 1500, 0.9, 1), (13.45, 2600, 0.9, 1), (13.75, 1500, 0.65, 0.3), (14.0, 3500, 0.9, 1), (14.4, 8200, 1.0, 1), (15.9, 8600, 0.9, 1),
        (16.0, 1700, 0.42, 0.2), (17.0, 1500, 0.40, 0.2), (18.2, 1550, 0.40, 0.2), (19.4, 1600, 0.42, 0.2), (19.6, 4200, 0.6, 1), (19.95, 2000, 0.45, 0.2), (20.2, 5200, 0.7, 1), (20.55, 2600, 0.5, 0.2),
        (20.8, 4500, 0.8, 1), (22.0, 7600, 0.72, 1), (24.4, 7700, 0.70, 1), (24.6, 6800, 0.6, 0.5), (25.2, 8800, 0.9, 1),
        (25.6, 8700, 0.55, 1), (27.0, 8800, 1.15, 1), (27.4, 8000, 1.2, 1), (28.75, 7500, 0.5, 1),
        (28.8, 8600, 0.9, 1), (29.6, 6000, 0.8, 0.3), (30.4, 7000, 0.9, 1), (31.2, 8300, 0.9, 1), (31.9, 6300, 0.75, 0.3), (33.4, 8800, 0.9, 1),
        (33.6, 8000, 0.7, 1), (33.9, 2400, 0.42, 0.6), (37.6, 2300, 0.42, 0.6), (38.4, 8200, 0.9, 1), (43.2, 8600, 0.85, 1), (47.6, 8900, 0.85, 1), (47.95, 9000, 0.7, 1),
        (48.0, 900, 0.0, 0), (58.6, 900, 0.0, 0), (58.65, 1500, 0.8, 1), (58.95, 2400, 0.8, 1), (59.2, 1800, 0.7, 0.4), (60.0, 7600, 1.0, 1),
    ]  # fmt: skip
    k = np.array(key, float)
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
    for t in (13.6, 13.7, 20.05, 20.12, 29.55, 29.68, 29.86, 31.85, 32.0, 32.12, 47.98):
        n = int(0.12 * R)
        put(spit, np.tanh(3 * band(rng.normal(0, 1, n), 120, 2600) * env(n, 0.0008, 0.018)), t, 0.8)
    y = (y + spit) * gain
    y = band(y, 45)
    # slow motion: deeper
    pan = np.interp(T, [0, 25.6, 26.8, 27.2, 27.21, 28.7, 28.8, 60], [0, 0.5, 0.2, -0.5, 0.0, -0.8, 0, 0])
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

    for t in (1.6, 20.8, 23.0, 25.6, 27.2, 28.8, 31.2, 38.4, 43.2):
        whoosh(t)
    thud(9.7, 0.6), whoosh(10.2, 0.8, 0.8, 200, 2000), clang(10.6, 0.5), thud(10.8, 0.8)
    thud(12.4, 1.2), clang(12.4, 0.8)
    cord(12.85, 0.5), cord(13.05, 0.9)
    water(26.4, 1.6, 0.35), water(27.4, 1.9, 0.75), water(28.9, 2.2, 0.45)
    thud(40.0, 0.9), whoosh(40.0, 0.35, 0.9, 200, 1500)
    for t in np.arange(43.2, 47.6, 0.045):  # the crowd claps
        put(x, clap(), t + rng.uniform(0, 0.04), 0.05 + 0.05 * rng.uniform())
    # crickets of the kitchen; the lid; a drop from his hair
    n = int(6.4 * R)
    q = np.arange(n) / R
    chirp = np.sin(2 * np.pi * 4350 * q) * (np.sin(2 * np.pi * 31 * q) > 0) * ((q % 1.15) < 0.42)
    put(x, band(chirp, 3000, 6000) * np.minimum(1, np.minimum(q / 0.05, (6.4 - q) / 0.3)), 48.15, 0.16)
    put(x, band(chirp, 3000, 6000)[: int(4.0 * R)], 55.9, 0.12)
    clang(49.2, 0.35)
    for t in (50.9, 53.4, 57.6):
        m = int(0.12 * R)
        w = np.arange(m) / R
        put(x, np.sin(2 * np.pi * np.cumsum(700 + 900 * w / 0.12) / R) * np.exp(-w / 0.03), t, 0.45)
    cord(58.45, 0.7)
    return np.stack([x, np.roll(x, 180)], 1)[:N]


if __name__ == "__main__":
    out = sys.argv[1]
    M, E, H = music(), engine(), hits()
    space = np.interp(T, [0, 0.1, 13.1, 13.2, 14.35, 14.45, 16.0, 20.8, 25.6, 28.8, 33.6, 60], [0.8, 0.8, 0.8, 0.35, 0.35, 0.8, 0.9, 0.85, 0.8, 0.8, 0.9, 0.9])[
        :, None
    ]
    y = 0.70 * M * space + 0.55 * E + 0.75 * H
    y = np.tanh(1.05 * y)
    y *= 0.89 / np.abs(y).max()
    for name, a in (("music", M), ("engine", E / np.abs(E).max() * 0.9), ("hits", H / np.abs(H).max() * 0.9), ("mix", y)):
        sf.write(f"{out}/{name}.wav", a.astype(np.float32), R, subtype="PCM_16")
        print(name, "rms", round(float(np.sqrt((a**2).mean())), 3), "peak", round(float(np.abs(a).max()), 3))
