"""Original lantern lullaby. F5 E5 A5 C5 D5, on beats 0, 1/2, 1 1/2, 2, 2 3/4.
A small sigh before the reach up, then a fall and a step home. The glass
answers in D major (F#5 E5 A5 C#5 D5). The last D descends into the pulse.
"""

import numpy as np

from film import FILM, shot

from ._common import SR, note, put, synth
from ._hits import METALS

STEP = 60 / FILM["bpm"]
TUNE = [note(k, 5) for k in ("F", "E", "A", "C", "D")]
MAJOR = [note(k, 5) for k in ("Gb", "E", "A", "Db", "D")]
RHYTHM = (0, 0.5, 1.5, 2, 2.75)


def _mallet(track, t, f, gain, pan, glass=False):
    g = synth.rng(f"bar {t} {f}")
    decay = 3.55 if glass else 0.89
    freqs = [f, 2.01 * f, 2.73 * f, 4.15 * f]
    times = [decay, decay * 0.55, decay * 0.24, decay * 0.13]
    x = synth.modes(g, decay, freqs, times, [1, 0.27, 0.18, 0.09], 0.026 if glass else 0.002, 0.0015 if glass else 0)
    if not glass:
        tap = synth.grain(g, 0.027, 540, 4900)
        x[:len(tap)] += 0.25 * tap
    put(track, synth.norm(x), t, gain, pan)


def _bow(track, t, f, dur, gain, pan, brass=False):
    g = synth.rng(f"seat {t} {f} {pan}")
    n = synth.ns(dur)
    x = synth.tt(n)
    motion = 0.0027 * synth.wander(g, n, 3) + 0.003 * np.sin(2 * np.pi * g.uniform(4.6, 5.7) * x)
    tone = synth.harm(f * (1 + motion), 14, 0.82 if brass else 1.3, g, 5500)
    swell = synth.env(n, [(0, 0), (dur * 0.36, 1), (dur * 0.72, 0.79), (dur, 0)])
    tone = synth.svf(tone, 360 + (2400 if brass else 3850) * swell)
    put(track, tone * swell, t, gain, pan)


def _ensemble(track, start, stretch, duration):
    for i, (beat, f) in enumerate(zip(RHYTHM, TUNE)):
        t = start + beat * stretch
        dur = min(duration - beat * stretch, (1.35 if i < 4 else 2.3) * stretch)
        for side in (-1, 1):
            _bow(track, t, f * (1 + side * 0.002), dur, 0.066, 0.7 * side)
        _bow(track, t, f / 4, dur, 0.095, 0.1, True)
    for i, f in enumerate(METALS):
        _bow(track, start, f / 2, duration, 0.075, (i - 1) * 0.51, True)


def _past(track):
    g = synth.rng("silk")
    for i, t in enumerate(np.arange(20.5, 24, STEP / 2)):
        f = note(("A", "C", "G", "D", "F", "C", "D")[i % 7], 4)
        put(track, synth.pluck(g, f, 0.73), t, 0.19, 0.51 * np.sin(i))
    _bow(track, 23.5, note("G", 4), 0.97, 0.082, 0.25)
    for i, f in enumerate(METALS):
        _bow(track, 25.75, f, 2.62, 0.082, (i - 1) * 0.52)
    # A bar of bass keeps returning, even when the print catches.
    for bar in np.arange(28, 40, 4 * STEP):
        for beat, f in zip((0, 1.5, 2, 3), (73.42, 110, 73.42, 146.83)):
            put(track, synth.pluck(synth.rng(f"ostinato {beat}"), f, 0.81, 0.25), bar + beat * STEP, 0.26)
    for i, f in enumerate((440, 587.33, 880, 733.33, 880)):
        _bow(track, 32.5 + i * 0.34, f, 0.43, 0.079, -0.21, True)

    # The three drum skins provide the chord on impact and again on beat four.
    for i, event in enumerate(shot("S12")["events"]):
        t = event["t"]
        for k, f in enumerate(METALS):
            _bow(track, t, f, 0.92 if i < 3 else 1.9, 0.076 if i in (0, 3) else 0.032, 0.41 * (k - 1))
            if i == k or i == 3:
                _mallet(track, t, 2 * f, 0.16, 0.4 * (k - 1))


def _drums(track):
    g = synth.rng("drums")
    n = synth.ns(0.38)
    x = synth.tt(n)
    kick = np.sin(2 * np.pi * np.cumsum(55 + 95 * np.exp(-x / 0.028)) / SR) * synth.perc(n, 0.001, 0.55)
    for a, b in ((45, 48.5), (73.5, 82.5)):
        for i, t in enumerate(np.arange(a, b, STEP / 4)):
            if i % 4 == 0 and t != shot("S12")["t0"]:
                put(track, kick, t, 0.24)
            if i % 8 == 4 or i % 16 == 15:
                skin = synth.modes(g, 0.28, [188, 309, 460], [0.29, 0.19, 0.12], [1, 0.54, 0.25])
                put(track, skin + synth.grain(g, 0.28, 790, 7600), t, 0.16, -0.18)
            put(track, synth.grain(g, 0.087, 5100, 11900), t, 0.09 if i % 4 == 2 else 0.046, 0.43)
    for i, t in enumerate(82.5 - 2.1 * np.linspace(1, 0, 43, endpoint=False)**1.6):
        snare = synth.grain(g, 0.17, 250, 6200)
        put(track, snare, t, 0.075 + 0.003 * i, (-1)**i * 0.35)


def _lanterns(track):
    for i, event in enumerate(shot("S14")["events"]):
        for beat, f in zip(RHYTHM, TUNE):
            _mallet(track, event["t"] + beat * STEP * (1 + 0.21 * i), f, 0.083, -0.68 if i == 0 else 0.68)
    _ensemble(track, 67.62, STEP * 2, 4.34)
    for i, flower in enumerate(shot("S23")["flowers"]):
        _mallet(track, flower["t"], MAJOR[i % 5], 0.085, np.tanh(flower["pos"][0] / 12), True)
    for k, f in enumerate((587.33, 880, 1108.73, 1318.51)):
        _bow(track, 95 + k * 0.37, f, 4 - k * 0.37, 0.04, (-1)**k * 0.6)
    for i in range(7):
        _mallet(track, 99 + i * STEP, 220 * 2**((4 * i - i // 2) / 12), 0.14, 0.78 - 0.26 * i, True)
    _ensemble(track, shot("S26")["ignite"]["t"], STEP, 2.0)
    for beat, f in zip(RHYTHM, TUNE):
        _mallet(track, 109.875 + beat * 1.5, f / 2, 0.106, 0)


def music(track):
    _past(track)
    _drums(track)
    _lanterns(track)
    # Freeze mid-note at the steps and at the ignition of the engraving.
    for t, end in ((23.95, 25.75), (34.1, 36)):
        start = round(t * SR)
        tail = round(end * SR)
        track[:, start-192:start] *= np.linspace(1, 0, 192)
        track[:, start:tail] = 0
