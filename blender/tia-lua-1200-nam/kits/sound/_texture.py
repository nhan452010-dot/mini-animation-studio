"""Close, physical sounds. No recorded material, speech or guide track."""

import numpy as np

from film import camera_at, shot
from kits.pyro.flight import fly, wind
from kits.pyro.kinds import flowers

from ._common import SR, note, put, synth
from ._hits import boom

SCALE = [note(n, k) for n, k in (("D", 5), ("F", 5), ("G", 5), ("A", 5), ("C", 6), ("D", 6), ("F", 6))]          # red to violet


def _air(track, a, b, lo, hi, level, attack=0.08, release=0.25, pan=None):
    g = synth.rng(f"air {a} {lo}")
    n = synth.ns(b - a)

    def gust(r):
        band = synth.bp(synth.coloured(r, n), lo, hi)
        return band * (1 + 0.6 * synth.wander(r, n, 2.7))

    x = synth.wide(g, gust) if pan is None else gust(g)
    put(track, synth.fade(synth.norm(x), attack, release), a, level, pan)


def _ticks(track, a, b, rate, level, lo=1800, hi=9000):
    g = synth.rng(f"embers {a}")
    x = synth.crackle(g, synth.ns(b - a), rate, lo, hi, 0.009)
    put(track, synth.fade(x, 0.01, 0.04), a, level, 0.36 * synth.wander(g, len(x), 9))


def _call(track, t, f, dur, level, pan, vowel="a"):
    g = synth.rng(f"call {t}")
    x = synth.voice(g, dur, [(0, f * 0.8), (dur * 0.3, f), (dur, f * 0.68)], [(0, vowel), (dur, "o")], breath=0.27)
    put(track, synth.lp(x, 1550), t, level, pan)


def _workshop(track):
    # Carry one sample stream across the cut. The furnace is already burning when we arrive.
    g = synth.rng("kiln")
    n = synth.ns(13.25)
    x = synth.wide(g, lambda r: synth.bp(synth.coloured(r, n, 1.3), 55, 370))
    x = synth.fade(synth.norm(x), 1.6, 0.18)
    put(track, x, -2.5, 0.105)
    put(track, x, 113.5, 0.105)
    _ticks(track, 0.14, 10.72, 17, 0.095)
    _air(track, 9.5, 10.68, 540, 3800, 0.19, 0.37, 0.61, -0.29)

    a = shot("S02")["front"]["t"]
    n = synth.ns(shot("S03")["t0"] - 0.1 - a)
    u = synth.tt(n) / (n / SR)
    fizz = synth.svf(synth.white(g, n), 990 + 6900 * u**2, 2.1, "bp")
    put(track, synth.fade(synth.norm(fizz) * (0.15 + u), 0.025, 0.003), a, 0.33)
    _ticks(track, a, 12.4, 60 + 420 * u, 0.19)
    _air(track, 12.7, 16.1, 80, 920, 0.27)
    _ticks(track, 12.74, 16.0, 70, 0.13, 450, 5400)
    for t in sorted(g.uniform(12.91, 14.8, 35)):
        f = g.uniform(540, 1060)
        chip = synth.modes(g, 0.2, [f, 1.57 * f, 4.38 * f], [0.14, 0.11, 0.07], [0.7, 0.5, 0.4])
        put(track, chip, t, g.uniform(0.025, 0.092), g.uniform(-0.8, 0.8))
    _call(track, 13.56, 252, 0.48, 0.062, -0.6)
    _call(track, 14.16, 367, 0.37, 0.045, 0.65)
    for i, t in enumerate((16.1, 16.32, 16.54, 16.78, 17.03)):
        _air(track, t, t + 0.17, 1200, 6700, 0.14, 0.025, 0.1, 0.16 * (i - 2))
    _air(track, 17.35, 18.5, 390, 4500, 0.19, 0.46)
    _ticks(track, 17.49, 18.5, 70, 0.1)


def _court(track):
    g = synth.rng("palace")
    turn = shot("S06")["pyro"][0]["spin"]
    n = synth.ns(25.32 - 20.05)
    t = synth.tt(n)
    spin = np.sin(2 * np.pi * turn * t)
    whistle = synth.svf(synth.white(g, n), 880 + 327 * t + 260 * spin, 16, "bp")
    put(track, synth.fade(synth.norm(whistle) * (0.74 + 0.26 * spin), 0.45, 0.024), 20.05, 0.32, np.sin(4 * t) * 0.77)
    for t, pan in ((21.4, 0.6), (22.2, -0.6), (23.0, 0.5), (23.95, -0.5)):
        _air(track, t - 0.07, t + 0.26, 520, 4500, 0.15, 0.055, 0.21, pan)
        _air(track, t, t + 0.4, 730, 2100, 0.11, 0.11, 0.23, -pan)
    for t, gain in ((22.35, 0.17), (22.51, 0.085), (22.6, 0.033)):
        put(track, synth.modes(g, 0.78, [785, 1424, 3150], [0.68, 0.33, 0.21], [1, 0.65, 0.4], detune=0.002), t, gain, 0.5)
    _air(track, 25.75, 28.2, 130, 2700, 0.41, 0.08, 0.77)
    _ticks(track, 25.75, 28.2, 240, 0.18, 900, 7700)
    _air(track, 28, 32.5, 100, 1350, 0.12)
    for i, wave in enumerate(shot("S08")["events"]):
        a = wave["t"]
        _air(track, a, a + 1.24, 470, 6700, 0.28 + i * 0.035, 0.13, 0.89)
        if i % 2 == 0:
            bell = synth.modes(g, 2.1, [218, 439, 528, 655], [2.4, 1.8, 1.2, 0.92], [1, 0.7, 0.5, 0.3], detune=0.002)
            put(track, bell, a + 170 / 343, 0.042, -0.5)
    for i in range(10):
        _call(track, 31.65 + i * 0.022, g.uniform(165, 320), 0.66, 0.026, g.uniform(-0.8, 0.8))
    _air(track, 32.5, 33.3, 1450, 6600, 0.13, 0.055, 0.55)
    _ticks(track, 32.7, 34.1, 12, 0.045)
    _air(track, 34.1, 36.0, 330, 3500, 0.22, 0.4)
    _ticks(track, 34.1, 36, 120, 0.21)
    _air(track, 36, 40, 180, 1200, 0.07)
    _air(track, 40.55, 44.78, 230, 2600, 0.12)
    _ticks(track, 40.55, 42.91, 29, 0.08)


def _valley(track):
    g = synth.rng("mortar pit")
    _air(track, 48.5, 53, 130, 950, 0.105)
    for t in (49.1, 50.45, 51.75):
        rope = synth.stick_slip(g, 0.87, [(0, 33), (0.62, 155), (0.87, 40)], [175, 574, 1170], [0.07, 0.035, 0.017], [1, 0.6, 0.35])
        put(track, rope, t, 0.144, -0.18)
        for k in range(5):
            f = g.uniform(1100, 1470)
            link = synth.modes(g, 0.26, [f, f * 1.64, f * 3.1], [0.25, 0.15, 0.13], [1, 0.7, 0.6])
            put(track, link, t + k * 0.065 + g.uniform(0, 0.04), 0.046, 0.35)
    _call(track, 50.85, 165, 0.48, 0.087, -0.45, "o")

    fuse = shot("S15")["pyro"][0]
    n = synth.ns(fuse["t1"] - fuse["t"])
    angle = np.linspace(0, 2 * np.pi, n)
    fizz = synth.bp(synth.white(g, n), 1800, 9000) + 2 * synth.crackle(g, n, 150, 2000, 9000, 0.004)
    fizz = synth.svf(fizz, 7100 + 4300 * np.cos(angle))
    put(track, synth.fade(synth.norm(fizz), 0.008, 0.015), fuse["t"], 0.3, -np.sin(angle))

    a = shot("S16")["t0"]
    cloud, end, cut = [e["t"] for e in shot("S16")["events"]]
    n = synth.ns(end - a)
    t = synth.tt(n)
    f = 620 + 335 * t + 17 * np.sin(2 * np.pi * 6.5 * t)
    wind = synth.bp(synth.white(g, n), 220, 5300) + 0.24 * np.sin(2 * np.pi * np.cumsum(f) / SR)
    muffled = np.exp(-((t - (cloud - a)) / 0.28)**2)
    put(track, synth.fade(synth.svf(wind, 5400 - 4750 * muffled), 0.33, 0.8), a, 0.19)
    voices = synth.voice(g, 0.55, [(0, 260), (0.55, 217)], [(0, "a"), (0.55, "o")])
    times = np.linspace(0, 0.55, 60)
    heard, _, delay = synth.doppler(voices, 0, times, 6 + 143 * times)
    put(track, synth.lp(heard, 950), a + delay, 0.064, -0.35)
    _air(track, a, cut, 120, 900, 0.115, 0.75, 1.55)
    _air(track, cut, 67, 110, 610, 0.006)
    _call(track, 65.71, 410, 0.22, 0.009, -0.63, "o")
    _through(track)
    _ticks(track, 67.35, 72, 340, 0.21, 1300, 11200)
    _air(track, 68, 72, 900, 7100, 0.19, 0.77, 1.45)
    _air(track, 69.15, 71.05, 310, 1900, 0.18, 0.41, 1.12)


def crossings():
    """When the camera of S17 passes each colour of the shell on its way in: [(second, layer)], read from the flight itself. A layer it does not enter counts when it is nearest."""
    s, out = shot("S17"), []
    times = np.arange(66.5, 69.0, 1 / 240)
    eye = np.array([camera_at(s, t).pos for t in times])
    for k, c in enumerate(c for c in s["pyro"] if c["kind"] == "shell"):
        age = (times - c["t"])[:, None]
        heart, _ = fly(np.array(c["pos"], float), np.zeros(3), c["drag"], age, wind(c), c["sink"], c["settle"])
        gap = np.linalg.norm(eye - heart, axis=1) - c["radius"] * (1 - np.exp(-c["drag"] * age[:, 0]))
        out.append((float(times[np.argmax(gap <= 0) if (gap <= 0).any() else np.argmin(gap)]), k))
    return out


def _through(track):
    """S17, inside the shell: the air we push before the bang, a gust and a glass note for each colour we break through, small flowers all round, and the long arc out."""
    g = synth.rng("through")
    n = synth.ns(2.05)
    u = np.linspace(0, 1, n)
    rush = synth.svf(synth.white(g, n), 260 + 2900 * u ** 3, 0.9, "bp") * u ** 4
    put(track, synth.fade(synth.norm(rush), 0.02, 0.012), 64.92, 0.17)                       # it breaks off 30 ms before the bang: that gap makes the bang larger
    for t, k in crossings()[1:]:                                                             # the first colour is broken by the bang itself
        w = np.linspace(-1, 1, synth.ns(0.30))
        whip = synth.svf(synth.white(g, len(w)), 3400 - 2300 * w + 240 * k, 1.6, "bp") * np.exp(-(w / 0.36) ** 2)
        put(track, synth.norm(whip), t - 0.15, 0.14, (-1) ** k * 0.75 * w)
        f = SCALE[k]
        put(track, synth.modes(g, 1.3, [f, 2.76 * f, 5.4 * f], [1.1, 0.5, 0.22], [1, 0.32, 0.14]), t, 0.08, (-1) ** k * 0.45)
    for f in flowers(next(c for c in shot("S17")["pyro"] if c["kind"] == "flowers")):
        d = np.linalg.norm(camera_at(shot("S17"), f["t"]).pos - f["pos"])
        pop = synth.lp(boom(f"flower{f['seed']}", 0.2, 1.4, 0.4), 9000 * np.exp(-d / 260) + 700)
        put(track, pop, f["t"], 0.30 * min(1, 90 / d), float(np.clip(g.normal(0, 0.45), -0.8, 0.8)))
    n = synth.ns(1.9)
    w = np.linspace(-1, 1, n)
    arc = synth.svf(synth.white(g, n), 700 + 1500 * np.exp(-((w - 0.1) / 0.4) ** 2), 1.0, "bp") * np.hanning(n)
    put(track, synth.norm(arc), 68.7, 0.17, 0.85 * w)


def _flight(track):
    g = synth.rng("suspension")
    n = synth.ns(1.04)
    f = np.linspace(290, 1720, n) * (1 + 0.018 * synth.wander(g, n, 24))
    put(track, synth.fade(synth.harm(f, 4, 1.3), 0.12, 0.54), 73, 0.07)
    _air(track, 73.4, 78, 100, 3700, 0.22)
    for cue in shot("S20")["pyro"]:
        if cue["kind"] == "comet":
            t = synth.tt(synth.ns(cue["seconds"]))
            jet = synth.svf(synth.white(g, len(t)), 900 + 1000 * t, 8, "bp")
            put(track, synth.fade(jet, 0.03, 0.9), cue["t"], 0.095, cue["pos"][0] / 95)
    for i, a in enumerate(np.arange(74.28, 75.81, 0.14)):
        u = np.linspace(-1, 1, synth.ns(0.25))
        whip = synth.svf(synth.white(g, len(u)), 2100 - 1300 * u, 2.0, "bp")
        put(track, whip * np.hanning(len(u)), a, 0.22, (-1)**i * (0.56 + 0.38 * u))
    _air(track, 75.96, 76.75, 140, 8900, 0.4, 0.18, 0.46)
    _air(track, 76.32, 77.75, 760, 5700, 0.19)
    _air(track, 77.85, 82.5, 90, 740, 0.14)
    d = shot("S21")["drones"]
    n = synth.ns(d["t1"] - d["t0"])
    spread = synth.env(n, [(0, 1), (d["form"] - d["t0"], 0), (d["open"] - d["t0"], 0), (d["t1"] - d["t0"], 1)])
    for i in range(12):
        pitch = 220 + (i - 5.5) * 16 * spread + 0.7 * synth.wander(g, n, 8)
        put(track, synth.fade(synth.harm(pitch, 5, 0.94, g), 0.34, 0.1), d["t0"], 0.021, (i - 5.5) / 7)


def _river(track):
    _air(track, 82.5, 95, 180, 930, 0.031)
    _air(track, 82.53, 86.7, 1100, 2900, 0.011, 0.95, 0.69, -0.73)
    n = synth.ns(0.21)
    t = synth.tt(n)
    drop = np.sin(2 * np.pi * (460 * t + 4700 * t**2)) * synth.perc(n, 0.001, 0.195)
    put(track, drop, 83.03, 0.082, 0.26)
    _, stop, light = [e["t"] for e in shot("S22")["events"]]
    _air(track, stop, light, 2250, 10700, 0.108, 0.04, 0.415)
    put(track, synth.fade(np.sin(2 * np.pi * 1174.66 * synth.tt(synth.ns(2.36))), 0.18, 1.26), light, 0.016)
    _air(track, 95, 97.65, 260, 4300, 0.22, 0.57, 1.94)


def _garden(track):
    g = synth.rng("garden")
    _air(track, 109.5, 114.6, 180, 1290, 0.071)
    t = synth.tt(synth.ns(3.4))
    _ticks(track, 109.5, 112.9, 270 + 230 * np.cos(8 * np.pi * t), 0.22, 2250, 11200)
    _ticks(track, 113, 114.4, 22, 0.082)
    for i, f in enumerate((314, 288, 256)):
        _call(track, 110.36 + i * 0.18, f, 0.155, 0.043, 0.68)
    door = synth.stick_slip(g, 0.47, [(0, 150), (0.4, 41)], [373, 940], [0.06, 0.04], [1, 0.65])
    put(track, door, 111.61, 0.062, -0.6)
    put(track, synth.modes(g, 0.36, [124, 302, 1300], [0.35, 0.2, 0.06], [1, 0.7, 0.3]), 112.08, 0.11, -0.57)


def _letters(track):
    """The four great captions catch fire (title, the Empress, the question, the end): a breath of sparks, hardly more than a feeling."""
    for t in (0.5, 26.05, 86.75, 112.4):
        burn = synth.tt(synth.ns(0.9))
        _ticks(track, t, t + 0.9, 160 * np.exp(-burn / 0.22) + 9, 0.10, 2600, 10500)


def texture(track):
    for scene in (_workshop, _court, _valley, _flight, _river, _garden, _letters):
        scene(track)
