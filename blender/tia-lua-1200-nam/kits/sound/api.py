"""Sound kit. Deterministic stereo for all 28 shots.

    stems() -> {"hits", "texture", "beat", "music"}   each (2, n) float at 48 kHz, n = the whole film
    mix(stems, voice=None) -> (2, n)                  finished mix at -14 LUFS, true peak below -1 dB; `voice` (2, n) ducks the rest

Every hit is read from the fireworks cues and beats in the shot files, so sound and picture cannot drift apart. Silence is written, not left over: see QUIET.
"""
import numpy as np

from film import shot

from ._common import C as C, N, SR, note, put, synth
from ._hits import boom as boom, hits as _hits
from ._texture import texture as _texture

DEAD = [(10.75, 11.0), (12.4, 12.5), (25.32, 25.75), (44.78, 45.0), (59.0, 59.5)]
SPACE = (102.3, shot("S26")["ignite"]["t"])
QUIET = DEAD + [(64.5, 67.0), (82.5, 86.7), SPACE]


def heart(strong=1.0):
    t = synth.tt(synth.ns(0.235))
    phase = 2 * np.pi * np.cumsum(note("D", 2) * (1 + 0.41 * np.exp(-t / 0.026))) / SR
    wave = np.sin(phase) + 0.22 * np.sin(2 * phase) + 0.16 * np.sin(3 * phase)
    return strong * wave * synth.perc(len(t), 0.009, 0.355)


def _beat(track):
    for a, b, level in ((0, 11, 0.32), (49, 53, 0.29), (114, 116, 0.32)):
        for t in range(a, b):
            put(track, heart(), t, level)
            put(track, heart(0.58), t + 0.24, level)
    for sid in ("S15", "S23"):
        for t in shot(sid)["beats"]:
            put(track, heart(), t, 0.39)
            put(track, heart(0.62), t + 0.24, 0.39)
    for t in (63.5, 64.0):
        put(track, heart(), t, 0.25)


def _music(track):
    dry = np.zeros((2, N))
    g = synth.rng("music")

    def pad(t0, t1, names, level, bright=900):
        n = synth.ns(t1 - t0 + 0.6)
        for k, (a, o) in enumerate(names):
            f = note(a, o) * (1 + 0.002 * synth.wander(g, n, 3))
            tone = synth.lp(synth.harm(f, 14, 1.35, g, 5000), bright)
            put(dry, tone * synth.env(n, [(0, 0), (min(0.5, (t1 - t0) / 3), 1), (t1 - t0, 0.85), (t1 - t0 + 0.6, 0)]), t0, level / len(names), (-1) ** k * 0.35)

    def drum(t, kind, level):
        n = synth.ns(0.4)
        x = synth.tt(n)
        if kind == "low":
            y = np.sin(2 * np.pi * np.cumsum(48 + 90 * np.exp(-x / 0.03)) / SR) * np.exp(-x / 0.13)
        else:
            y = synth.bp(synth.white(g, n), 900 if kind == "mid" else 5000, 5000 if kind == "mid" else 12000) * np.exp(-x / (0.05 if kind == "mid" else 0.02))
        put(dry, y, t, level)

    def plucks(t0, t1, step, scale, level, octave=4):
        for i, t in enumerate(np.arange(t0, t1 - 1e-6, step)):
            put(dry, synth.pluck(g, note(scale[(i * 2) % len(scale)], octave + (i % 3 == 0)), 1.2, 0.6), t, level * (1 if i % 4 == 0 else 0.7), 0.4 * np.sin(i))

    pad(0.0, 10.35, [("D", 2), ("A", 2)], 0.16, 380)
    pad(8.3, 10.35, [("Eb", 4), ("D", 4)], 0.06)
    for k, t in enumerate(np.arange(18.5, 25.3, 0.25)):                        # small drums, faster and louder towards the throne
        drum(t, "low" if k % 4 == 0 else "mid", 0.16 + 0.22 * (t - 18.5) / 6.8)
    plucks(20.5, 25.25, 0.25, ["D", "F", "G", "A", "C"], 0.14)
    pad(26.0, 28.2, [("D", 3), ("A", 3), ("D", 4), ("F", 4)], 0.30)
    for t0, ch in ((28.0, [("Bb", 2), ("F", 3), ("Bb", 3), ("D", 4)]), (30.0, [("C", 3), ("G", 3), ("C", 4), ("E", 4)]), (32.0, [("D", 3), ("A", 3), ("D", 4), ("F", 4)])):
        pad(t0, t0 + 2.0, ch, 0.36, 1400)
    plucks(32.5, 36.0, 0.25, ["D", "A", "F", "E", "D", "C"], 0.12, 5)
    pad(36.0, 42.9, [("D", 2), ("D", 3)], 0.20, 500)                           # seven hundred years on one note
    for t0, t1, lv in ((45.0, 48.5, 1.0), (73.5, 82.4, 1.0)):                  # colour: the first full beat
        for t in np.arange(t0, t1, 0.5):
            drum(t, "low", 0.55 * lv)
            drum(t + 0.25, "high", 0.16 * lv)
            if round((t - t0) * 2) % 2:
                drum(t, "mid", 0.30 * lv)
        plucks(t0, t1, 0.125, ["D", "F", "A", "C", "E", "A"], 0.10 * lv, 4)
    chords = [[("D", 3), ("A", 3), ("F", 4)], [("Bb", 2), ("F", 3), ("D", 4)], [("F", 3), ("C", 4), ("A", 4)], [("C", 3), ("G", 3), ("E", 4)]]
    for k, t in enumerate(np.arange(45.0, 48.4, 1.0)):
        pad(t, t + 1.0, chords[k % 4], 0.34, 1800)
    pad(48.5, 57.0, [("Bb", 2), ("F", 3), ("D", 4)], 0.14, 700)
    plucks(48.5, 57.0, 1.0, ["D", "F", "A", "C"], 0.12, 4)
    for k, t in enumerate(np.arange(67.0, 72.0, 2.5)):
        pad(t, t + 2.5, [("Bb", 2), ("F", 3), ("D", 4), ("A", 4)] if k == 0 else [("C", 3), ("G", 3), ("E", 4), ("G", 4)], 0.42, 1600)
    for k, t in enumerate((72.0, 72.5, 73.0)):
        put(dry, synth.modes(g, 0.3, [note("A", 5)], [0.25], [1.0]), t, 0.10)
    for k, t in enumerate(np.arange(73.5, 82.4, 2.0)):
        pad(t, min(t + 2.0, 82.4), chords[k % 4], 0.36, 2000)
    put(dry, synth.modes(g, 3.5, [note("D", 5), note("A", 5), note("D", 6)], [3.2, 2.6, 2.0], [1, 0.5, 0.3], 0.02), 87.2, 0.12)
    for k, t in enumerate(np.arange(89.0, 103.0, 2.0)):
        pad(t, t + 2.0, [[("D", 3), ("A", 3), ("E", 4)], [("Bb", 2), ("F", 3), ("C", 4), ("E", 4)], [("F", 3), ("C", 4), ("G", 4)]][k % 3], 0.20 + 0.02 * k, 1100 + 150 * k)
    plucks(89.5, 103.0, 0.5, ["D", "E", "A", "C", "F", "E"], 0.08, 5)
    pad(107.5, 109.6, [("D", 2), ("D", 3), ("A", 3), ("F", 4), ("A", 4)], 0.50, 1800)
    for t, a, o in ((110.0, "A", 4), (111.0, "F", 4), (112.0, "D", 4), (113.3, "D", 5)):
        put(dry, synth.pluck(g, note(a, o), 2.6, 0.35), t, 0.22)
    wet = synth.convolve(dry, synth.impulse_response("hall", 2.6, 0.35, 0.02, [(0.031, 0.25), (0.047, 0.2)], 0.55))
    track += dry + 0.5 * wet


def _gate(windows, close=0.005):
    """Close just before a rest. Leave the next attack intact, including its first 2 ms."""
    gate = np.ones(N)
    fade = np.cos(np.linspace(0, np.pi / 2, synth.ns(close)))**2
    for a, b in windows:
        start = round(a * SR)
        gate[start - len(fade):start] *= fade
        gate[start:round(b * SR)] = 0
    return gate


def stems() -> dict[str, np.ndarray]:
    out = {}
    for name, make in (("hits", _hits), ("texture", _texture), ("beat", _beat), ("music", _music)):
        track = np.zeros((2, N))
        make(track)
        rests = DEAD + [SPACE] if name == "texture" else QUIET
        track *= _gate(rests)
        out[name] = track
    return out


def mix(stem: dict[str, np.ndarray], voice: np.ndarray | None = None) -> np.ndarray:
    x = 0.95 * stem["hits"] + 0.8 * stem["texture"] + 0.9 * stem["beat"] + 0.62 * stem["music"]
    if voice is not None:
        level = np.sqrt(synth.lp(np.maximum(voice ** 2, 0).sum(0), 4, 1).clip(0))
        x = x / (1 + 1.6 * np.clip(level / 0.05, 0, 1)) + voice
    for _ in range(3):                                                        # the limiter lowers the loudness, so correct it a few times
        x = x * synth.db(-14.0 - synth.loudness(x))
        x = x * synth.limiter_gain(x)
    return x
