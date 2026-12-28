"""Heavy metal for the boat race, computed from nothing: two rhythm guitars, bass, double kick, twin lead. 150 beats a minute, D minor.

Every string is a Karplus-Strong loop; a whole take is summed clean and then driven through one amplifier and one cabinet, as in life."""

import numpy as np
from scipy.signal import lfilter
from sound import N, R, T, band, feast_drum, hz, put
from timing import BEAT, END, HOOK, START, at

S = BEAT / 4  # a sixteenth
rng = np.random.default_rng(21)


# ---------------------------------------------------------------- strings
def pick(m, d, mute=False, cents=0.0, hard=0.7, vibrato=0.0):
    """One plucked string. mute: the palm lies on the bridge."""
    f = hz(m) * 2 ** (cents / 1200)
    n = int(d * R)
    p = R / f - 0.5
    k, frac = int(p), p - int(p)
    b = rng.uniform(-1, 1, k + 1)
    soft = np.convolve(b, np.ones(5) / 5, "same")
    b = soft * (1 - hard) + b * hard
    pos = max(1, int(0.13 * k))
    b = b - np.roll(b, pos)
    x = np.zeros(n)
    x[: min(n, k + 1)] = b[: min(n, k + 1)]
    g = 0.955 if mute else 0.9985 if m > 55 else 0.9978
    a = np.zeros(k + 3)
    a[0] = 1
    damp = 0.62 if mute else 0.50  # share of the older sample: the darker, the shorter
    h = g * np.array([(1 - frac) * (1 - 0.5 * damp), frac * (1 - 0.5 * damp) + (1 - frac) * 0.5 * damp, frac * 0.5 * damp])
    a[k : k + 3] = -h
    x = lfilter([1.0], a, x)
    t = np.arange(n) / R
    if vibrato:
        w = vibrato * np.clip((t - 0.12) / 0.15, 0, 1) * np.sin(2 * np.pi * 5.8 * t)
        x = np.interp(np.cumsum(2 ** (w / 12)) - 1, np.arange(n), x)
    e = np.minimum(1, (d - t) / 0.006)
    return x * (e * np.exp(-t / 0.055) * 1.25 if mute else e)


def amp(x, gain=26.0, dark=5200, body=1.0):
    """Preamplifier, two valves, a closed cabinet with four speakers."""
    x = band(x, 95)
    x = x + 1.6 * band(x, 650, 2600)
    x = np.tanh(gain * x + 0.12) - np.tanh(0.12)
    x = band(x, 60, 7000)
    x = np.tanh(2.2 * x)
    y = band(x, 75, dark, 3)
    return y + 0.75 * body * band(y, 85, 150) - 0.42 * band(y, 330, 620) + 0.55 * band(y, 2000, 3600)


# ---------------------------------------------------------------- drums
def kick():
    t = np.arange(int(0.22 * R)) / R
    x = np.sin(2 * np.pi * np.cumsum(50 + 130 * np.exp(-t / 0.014)) / R) * np.exp(-t / 0.075)
    click = band(rng.normal(0, 1, len(t)), 2600, 8000) * np.exp(-t / 0.0035) + 0.5 * np.sin(2 * np.pi * 3600 * t) * np.exp(-t / 0.003)
    return np.tanh(2.2 * x + 0.75 * click)


def snare():
    t = np.arange(int(0.42 * R)) / R
    body = np.sin(2 * np.pi * (188 + 60 * np.exp(-t / 0.01)) * t) * np.exp(-t / 0.07) + 0.6 * np.sin(2 * np.pi * 331 * t) * np.exp(-t / 0.045)
    wires = band(rng.normal(0, 1, len(t)), 1400, 9500) * (np.exp(-t / 0.075) + 0.25 * np.exp(-t / 0.16))
    return np.tanh(1.7 * body + 1.5 * wires) * 0.9


def cymbal(d, lo=2600, seed=1, bite=1.0):
    r = np.random.default_rng(seed)
    n = int(min(4 * d, 2.6) * R)
    t = np.arange(n) / R
    x = sum(np.sin(2 * np.pi * f * t + r.uniform(0, 6.28) + 1.5 * np.sin(2 * np.pi * f * 0.41 * t)) for f in r.uniform(lo, 11500, 34)) / 9
    x = x + 1.1 * band(r.normal(0, 1, n), lo + 1200)
    return x * (np.exp(-t / d) + 0.8 * bite * np.exp(-t / 0.03)) * np.minimum(1, t / 0.0006) * 0.42


def tom(p):
    t = np.arange(int(0.5 * R)) / R
    x = np.sin(2 * np.pi * np.cumsum(p * (1 + 0.5 * np.exp(-t / 0.03))) / R) * np.exp(-t / 0.16)
    return np.tanh(1.9 * x + 0.5 * band(rng.normal(0, 1, len(t)), 900, 5000) * np.exp(-t / 0.012))


# ---------------------------------------------------------------- riffs, in sixteenths: "." the muted low D, a number a chord, "-" it rings on, " " rest
D = 38
GALLOP = "0-...... 0-..3-.. 0-......5-3-1-3-".replace(" ", "")
CHASE = "0.0..0..3.3..3..5.5..5..6-5-3-1-"
BLAST = "0-..0..03-..1-..0-..0..06-5-3-1-"
GROOVE = "0---..0-....3-1-0---..0-..5-6-5-"
HYMN = "0-------8-------3-------10------"  # D, Bb, F, C


def take(L, riff, a, b, side, level=1.0):
    """One guitarist plays a riff from second a to b."""
    off, det = rng.normal(0, 0.003) + side * 0.004, side * 4.0
    n = int(round((b - a) / S))
    for i in range(n):
        c = riff[i % len(riff)] if riff is not HYMN else None
        if riff is HYMN:
            j = i % 32
            if j % 8:
                continue
            c = {0: 0, 8: 8, 16: 3, 24: 10}[j]
            root = D + c if c < 8 else D + c - 12
            for k in range(8):  # driven eighths of open chords
                if k % 2 == 0 and a + (i + k) * S < b:
                    for q in (0, 7, 12):
                        put(L, pick(root + (12 if root < 33 else 0) + q, 2 * S * (1.02 if k < 6 else 0.96), False, det + rng.normal(0, 1.5)), a + (i + k) * S + off, 0.8 * level)
            continue
        t = a + i * S + off + rng.normal(0, 0.0015)
        if c == ".":
            put(L, pick(D, S * 1.1, True, det), t, 1.0 * level)
            put(L, pick(D + 7, S * 1.0, True, det), t, 0.35 * level)
        elif c.isdigit():
            long = 1
            while i + long < n and riff[(i + long) % len(riff)] == "-":
                long += 1
            for q, g in ((0, 1.0), (7, 0.8), (12, 0.6)):
                put(L, pick(D + int(c) + q, long * S * 0.97, False, det + rng.normal(0, 1.5)), t, 0.85 * g * level)


def bassist(L, riff, a, b):
    for i in range(int(round((b - a) / S))):
        t = a + i * S
        if riff is HYMN:
            if i % 2 == 0:
                put(L, pick(D - 12 + {0: 0, 1: 8, 2: 3, 3: 10}[(i % 32) // 8], 2 * S, hard=0.4), t)
            continue
        c = riff[i % len(riff)]
        if c in ". ":
            put(L, pick(D - 12, S * 1.05, hard=0.4), t, 0.8 if c == "." else 0)
        elif c.isdigit():
            put(L, pick(D - 12 + int(c), 2 * S, hard=0.4), t)


def music():
    K, C = kick(), snare()
    ho, ride = cymbal(0.16, 4200, 4, 0.4), cymbal(0.5, 3300, 9, 1.4)
    crash, crash2, china = cymbal(0.75, 2300, 1), cymbal(0.62, 2900, 5), cymbal(0.34, 1500, 7, 1.6)
    toms, big = [tom(p) for p in (196, 147, 110, 82)], feast_drum(0.9, 1.3)
    M = N + 3 * R
    dr, over, gl, gr, bs = (np.zeros(M) for _ in range(5))
    lead1, lead2, clean, fx = (np.zeros(M) for _ in range(4))
    s = START

    def beat(a, b, kind, level=1.0, open_=True):
        n = int(round((b - a) / S))
        put(over, crash, a, 0.8 * level)
        for i in range(n):
            t, j = a + i * S, i % 16
            if kind == "thrash":  # snare on every off-beat eighth, feet run
                if j % 4 == 2:
                    put(dr, C, t, 0.95 * level)
                put(dr, K, t, (0.95 if i % 2 == 0 else 0.7) * level) if j % 4 != 2 else None
                put(over, ho, t, 0.55 * level) if i % 2 == 0 else None
            elif kind == "double":  # backbeat over sixteenths of the double kick
                put(dr, K, t, (0.95 if i % 4 == 0 else 0.72) * level)
                if j in (4, 12):
                    put(dr, C, t, 1.0 * level)
                if i % 4 == 0:
                    put(over, china if j in (0, 8) and i % 32 >= 16 else ride, t, 0.6 * level)
            elif kind == "half":
                if j in (0, 1, 6, 10, 11):
                    put(dr, K, t, 0.9 * level)
                if j == 8:
                    put(dr, C, t, 1.0 * level)
                if i % 4 == 0:
                    put(over, ho, t, 0.5 * level)
            if i % 32 == 16 and kind != "half":
                put(over, crash2, t, 0.6 * level)

    def fill(a, b, g0=0.5, g1=1.0, rate=1):
        n = int(round((b - a) / S * rate))
        for i in range(n):
            u = i / max(n - 1, 1)
            put(dr, C if (i // 2) % 5 == 0 else toms[min(3, int(u * 4))], a + i * S / rate, g0 + (g1 - g0) * u)
            put(dr, big, a + i * S / rate, 0.3 * (g0 + (g1 - g0) * u)) if i % 4 == 0 else None

    def band_(riff, a, b, kind, level=1.0):
        take(gl, riff, a, b, -1, level), take(gr, riff, a, b, 1, level), bassist(bs, riff, a, b), beat(a, b, kind, level)

    def solo(notes, t, up=None, g=1.0):
        """notes: (pitch, sixteenths). up: a second guitar plays the third above it in the key."""
        key = [62, 64, 65, 67, 69, 70, 72]  # D minor
        full = [k + 12 * o for o in range(-2, 4) for k in key]
        for m, d in notes:
            if m:
                long = d * S
                put(lead1, pick(m, long * 0.99, vibrato=0.45 if d >= 4 else 0.0, hard=0.8), t, g)
                if up:
                    q = full[full.index(m) + 2]
                    put(lead2, pick(q, long * 0.99, vibrato=0.45 if d >= 4 else 0.0, hard=0.8), t + 0.004, g)
            t += d * S

    def stab(t, d=0.7, notes=(0, 6, 12), g=1.1):
        for L in (gl, gr):
            for q in notes:
                put(L, pick(D + q, d, cents=rng.normal(0, 3)), t, g)
        put(bs, pick(D - 12, d, hard=0.4), t), put(dr, K, t), put(dr, big, t, 0.9), put(over, crash, t, 0.9)

    def slide(a, b, g=0.35):
        """The pick scrapes down the wound string."""
        n = int((b - a) * R)
        u = np.arange(n) / n
        f = 2600 * (1 - u) ** 1.3 + 260
        x = np.sign(np.sin(2 * np.pi * np.cumsum(f * 0.25) / R)) * rng.normal(0.7, 0.3, n)
        for L in (gl, gr):
            put(L, band(x, 300, 5000) * np.sin(np.pi * np.minimum(u * 1.1, 1)) ** 0.6, a, g)

    run = [(74, 1), (77, 1), (81, 1), (77, 1), (74, 1), (70, 1), (69, 1), (65, 1)]
    # the opening: the flight around the boat, up to the blow; then the market is quiet
    air, blow = at("0", 2.8 - HOOK), at("0", 5.2 - HOOK)
    band_(CHASE, 0.0, air, "double", 1.05)
    stab(air, 2.3, (0, 7, 12), 1.0), solo([(81, 23)], air, g=0.45), fill(blow - 0.4, blow, 0.5, 1.1), slide(blow - 0.8, blow, 0.4)
    stab(blow, 0.4, (0, 7, 12), 1.2)
    for L in (dr, over, gl, gr, bs, lead1, lead2):
        L[int(s["2"] * R) :] = 0
    # calm river: a clean guitar
    for i, m in enumerate((50, 57, 62, 65, 69, 65, 62, 57, 46, 53, 58, 62, 65, 62, 58, 53, 48, 55, 60, 64, 67, 64)):
        put(clean, pick(m, 1.6, hard=0.35), s["2"] + i * BEAT / 2 * 1.2, 0.9 if i % 8 == 0 else 0.6)
    stab(s["3a"], 1.1, (0, 6, 12, 18))
    for i in range(int(round((at("3b", 2.8) - s["3b"]) / S))):  # the storm gathers: muted low string, louder and louder
        t, u = s["3b"] + i * S, i / 28
        for L in (gl, gr):
            put(L, pick(D + (0 if u < 0.55 else 1), S * 1.1, True), t, 0.35 + 0.75 * min(u, 1))
        put(dr, K, t, 0.4 + 0.4 * min(u, 1)) if i % 2 == 0 else None
    fill(at("3b", 1.6), at("3b", 2.8), 0.4, 1.0)
    stab(at("3b", 2.8), 0.36, (0, 6, 12, 13), 1.3)
    slide(at("3c", 1.15), at("3c", 1.6), 0.5), fill(at("3c", 1.2), at("3c", 1.6), 0.7, 1.0, 1)
    band_(BLAST, at("3c", 1.6), s["4"], "double", 1.05)
    band_(GROOVE, s["4"], at("4", 4.0), "half", 0.75)
    fill(at("4", 4.0), s["5"], 0.5, 1.0), take(gl, "0-------", at("4", 4.0), s["5"], -1), take(gr, "0-------", at("4", 4.0), s["5"], 1)
    band_(GALLOP, s["5"], s["6"], "thrash")
    up, down = at("6", 2.8), at("6", 5.2)  # the boat leaves the water, and falls back into it
    band_(CHASE, s["6"], up, "double", 1.05)
    solo([*run, *[(m - 2 if m not in (77, 65) else m - 1, d) for m, d in run], (69, 2), (70, 2), (72, 2), (74, 2), (77, 4)], s["6"], g=0.9)
    stab(up, 2.3, (0, 7, 12), 1.0), solo([(81, 23)], up, g=0.55), fill(down - 0.4, down, 0.5, 1.1), slide(down - 0.8, down, 0.4)
    stab(down, 0.4, (0, 7, 12), 1.0), band_(BLAST, down, at("8", 0.8), "double", 1.08)  # the last bars are braked in mix.py
    solo([(81, 6), (79, 1), (77, 1), (77, 1), (76, 1), (74, 1), (72, 1), (74, 1), (72, 1), (70, 1), (69, 1), (70, 1), (69, 1), (67, 1), (65, 1), (74, 8)], down, True, 0.95)
    fill(s["9"] - 0.8, s["9"], 0.4, 1.0, 1), slide(s["9"] - 0.5, s["9"], 0.4)
    band_(CHASE, s["9"], s["10"], "double", 1.05)
    band_(HYMN, s["10"], s["11"], "thrash", 0.95)
    solo([(74, 6), (77, 2), (81, 8), (82, 6), (81, 2), (77, 4), (74, 4), (81, 6), (79, 2), (77, 4), (81, 4)], s["10"], True, 1.0)
    put(clean, pick(50, 2.4, hard=0.35), at("11", 4.9), 0.9), put(clean, pick(53, 2.4, hard=0.35), at("11", 5.1), 0.7)
    stab(at("12", 0.8), 0.9, (0, 6, 12))
    slide(at("12", 4.3), at("12", 4.8), 0.4), fill(at("12", 4.8), END, 0.5, 1.0)

    def echo(x, d, g, n=4):
        y = x.copy()
        for k in range(1, n + 1):
            y[int(d * k * R) :] += x[: len(x) - int(d * k * R)] * g**k
        return y

    G1, G2 = amp(gl, 24, 5000), amp(gr, 28, 5600, 0.9)
    A1, A2 = echo(amp(band(lead1, 200), 16, 4600, 0.2), BEAT * 0.75, 0.30), echo(amp(band(lead2, 200), 16, 4600, 0.2), BEAT * 0.5, 0.28)
    B = np.tanh(3.0 * band(bs, 40, 1100)) * 0.6 + 0.30 * band(np.tanh(14 * band(bs, 300)), 500, 2600)
    Q = 0.9 * clean + 0.5 * echo(clean, 0.24, 0.4)
    room = band(np.tanh(1.3 * dr), 180, 6500)
    room = sum(np.roll(room, int(d * R)) * g for d, g in ((0.013, 0.16), (0.021, 0.14), (0.034, 0.11), (0.055, 0.08), (0.083, 0.05)))
    side = lambda l, r, a: np.stack([l * np.sqrt((1 - a) / 2), r * np.sqrt((1 + a) / 2)], 1) * np.sqrt(2)
    y = 0.155 * side(G1, G1, -0.92) + 0.155 * side(G2, G2, 0.92) + 0.20 * side(A1, A1, -0.25) + 0.17 * side(A2, A2, 0.30)
    y += (0.62 * B + 0.80 * np.tanh(1.25 * dr))[:, None] + np.stack([room, np.roll(room, 310)], 1)
    y += 0.26 * np.stack([over, np.roll(over, 420)], 1) + 0.55 * np.stack([Q, np.roll(Q, 700)], 1)
    y = y[:N]
    muffled = band(y.T, None, 300).T * 0.9
    w = (np.clip((T - at("9", 1.6)) / 0.03, 0, 1) * np.clip((at("9", 3.2) - T) / 0.08, 0, 1))[:, None]
    y = y * (1 - w) + muffled * w
    deep = band(y.T, None, 420).T * 1.1  # while the boat flies the band is under water
    w = sum(np.clip((T - a - 0.12) / 0.18, 0, 1) * np.clip((b - 0.06 - T) / 0.25, 0, 1) for a, b in ((air, blow), (up, down)))[:, None] * 0.92
    y = y * (1 - w) + deep * w
    y *= (~((T > s["11"]) & (T < at("11", 4.85))))[:, None]
    cut = np.ones(N)  # hard stops: nothing rings on into the pull at the cord
    cut[(T > s["3c"]) & (T < at("3c", 1.14))] = 0
    y *= np.convolve(cut, np.ones(200) / 200, "same")[:, None]
    return np.tanh(0.95 * y) * 0.95
