"""Sound kit. Version 0 is a sketch, enough to feel the rhythm; lane C replaces the inside. The two functions keep their names, arguments and meaning.

    stems() -> {"hits", "texture", "beat", "music"}   each (2, n) float at 48 kHz, n = the whole film
    mix(stems, voice=None) -> (2, n)                  finished mix at -14 LUFS, true peak below -1 dB; `voice` (2, n) ducks the rest

Every hit is read from the fireworks cues and beats in the shot files, so sound and picture cannot drift apart. Silence is written, not left over: see QUIET.
"""
import sys
from pathlib import Path

import numpy as np

from film import FILM

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "styles" / "realistic" / "blender"))
from realkit import synth  # noqa: E402

SR, N = synth.SR, int(round(FILM["seconds"] * synth.SR))
QUIET = [(10.35, 11.0), (25.34, 25.75), (44.78, 45.0), (59.0, 59.5), (63.25, 67.0), (82.5, 83.2), (103.0, 107.5)]   # hits, texture and music are shut here; the heart (beat) goes on
DEAD = [(25.34, 25.75), (44.78, 45.0), (59.0, 59.5)]                      # and here not even the room: zero
C = {n: 440 * 2 ** ((i - 9) / 12) for i, n in enumerate("C Db D Eb E F Gb G Ab A Bb B".split())}


def note(name: str, octave: int) -> float:
    return C[name] * 2.0 ** (octave - 4)


def put(track, x, t, gain=1.0, pan=0.0):
    """Adds a mono or stereo sound that starts at film second t."""
    x = synth.pan(x, pan) if np.ndim(x) == 1 else x
    i = int(round(t * SR))
    a, b = max(0, -i), min(x.shape[1], N - i)
    if b > a:
        track[:, i + a:i + b] += gain * x[:, a:b]


def boom(name, size=1.0, dark=1.0, seconds=2.6):
    """A burst: crack, body, rumble. size 0.2 (cracker) .. 3 (the great shell)."""
    g, n = synth.rng(name), synth.ns(seconds * (0.5 + 0.5 * size))
    t = synth.tt(n)
    f = 46 / size ** 0.35 * (1 + 2.4 * np.exp(-t / 0.035))
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (0.22 * size ** 0.7))
    crack = synth.bp(synth.white(g, n), 300, 7000 / dark) * np.exp(-t / 0.018)
    rumble = synth.lp(synth.coloured(g, n, 1.6), 420 / dark) * np.exp(-t / (0.55 * size))
    return synth.fade(synth.norm(1.0 * body + 0.55 * crack + 0.9 * synth.norm(rumble)), 0.0005, 0.1)


def heart(strong=1.0):
    t = synth.tt(synth.ns(0.24))
    return strong * np.sin(2 * np.pi * np.cumsum(38 + 30 * np.exp(-t / 0.03)) / SR) * np.exp(-t / 0.07)


def _hits(track):
    for s in FILM["shots"]:
        for k, c in enumerate(s.get("pyro", [])):
            name = f'{s["id"]}{k}'
            if c["kind"] == "shell" and s["id"] not in ("S16", "S17", "S18"):
                size = np.clip(c["radius"] / 70, 0.5, 1.4)
                put(track, boom(name, size, 1.2), c["t"], 0.42 * size, np.clip(c["pos"][0] / 160, -0.7, 0.7))
                if c["t"] > 0.4 and s["id"] in ("S10", "S12"):
                    g, n = synth.rng("w" + name), synth.ns(0.5)
                    put(track, synth.svf(synth.white(g, n), 1500 + 1800 * np.linspace(0, 1, n), 14, "bp") * synth.env(n, [(0, 0), (0.4, 1), (0.5, 0)]), c["t"] - 0.5, 0.05)
            elif c["kind"] == "blast" and c.get("radius", 1) > 0.1:
                put(track, boom(name, 1.5 if s["id"] == "S03" else 1.1, 1.0), c["t"], 0.85)
            elif c["kind"] == "blast":
                g = synth.rng(name)
                f = {43.0: note("D", 3), 43.75: note("A", 3), 44.5: note("F", 4)}.get(c["t"], 200.0)
                put(track, synth.modes(g, 1.4, [f, 2 * f, 3.01 * f, 5.4 * f], [1.2, 0.7, 0.4, 0.2], [1, 0.5, 0.3, 0.15]) * 0.5, c["t"], 0.5)
                put(track, boom(name, 0.6, 1.0, 1.0), c["t"], 0.5)
            elif c["kind"] == "crackers":
                g = synth.rng(name)
                for i in range(c["count"]):
                    put(track, boom(f"c{i % 9}", 0.22, 0.7, 0.5), c["t"] + (c["t1"] - c["t"]) * (i + 0.6 * g.random()) / c["count"], 0.34 * g.uniform(0.6, 1.1), g.uniform(-0.6, 0.6))
            elif c["kind"] == "comet":
                g, n = synth.rng(name), synth.ns(c["seconds"])
                put(track, synth.svf(synth.white(g, n), 700 + 1100 * np.linspace(0, 1, n), 9, "bp") * synth.env(n, [(0, 0), (0.1, 1), (c["seconds"], 0)]), c["t"], 0.07, g.uniform(-0.7, 0.7))
    thump = boom("thump", 1.9, 2.2)
    put(track, thump, 59.5, 1.0)
    big = boom("great", 3.0, 0.9, 3.4)                                         # light at 64.5, sound at 67.0: 857 m of air
    put(track, big, 67.0, 1.25)
    put(track, boom("echo", 2.4, 3.0, 3.0), 68.55, 0.35, -0.5)
    g = synth.rng("whoosh")                                                    # cables and deck that shoot past the lens
    for i, t in enumerate(np.r_[np.arange(74.3, 75.7, 0.14), 76.05, 76.3]):
        n = synth.ns(0.26)
        put(track, synth.svf(synth.white(g, n), 500 + 1500 * np.sin(np.pi * np.linspace(0, 1, n)), 2.0, "bp") * np.hanning(n), t, 0.20, 0.8 * (-1) ** i)


def _texture(track):
    g = synth.rng("texture")

    def bed(t0, t1, lo, hi, level, points=None, colour=1.0):
        n = synth.ns(t1 - t0)
        x = synth.wide(g, lambda q: synth.bp(synth.coloured(q, n, colour), lo, hi))
        put(track, x / (np.abs(x).max() + 1e-9) * synth.env(n, points or [(0, 0), (0.3, 1), (t1 - t0 - 0.3, 1), (t1 - t0, 0)]), t0, level)

    def sparks(t0, t1, rate, level, lo=1800, hi=9000, pan=0.0):
        n = synth.ns(t1 - t0)
        put(track, synth.fade(synth.crackle(g, n, rate, lo, hi, 0.006), 0.02, 0.05), t0, level, pan)

    bed(0, 10.35, 40, 260, 0.16)                                               # the furnace
    sparks(0, 10.35, 14, 0.10)
    bed(11.0, 12.5, 900, 9000, 0.35, [(0, 0), (1.45, 1), (1.5, 0)], 0.3)       # the powder catches
    bed(12.7, 16.4, 60, 900, 0.30)
    sparks(12.7, 18.5, 60, 0.20, 500, 5000)
    bed(17.3, 18.5, 300, 4000, 0.20)
    n = synth.ns(4.8)                                                          # the ground rat spins
    spin = synth.svf(synth.white(g, n), 2300 + 700 * np.sin(2 * np.pi * 5 * synth.tt(n)), 5, "bp") * (0.6 + 0.4 * np.sin(2 * np.pi * 5 * synth.tt(n)))
    put(track, np.stack([spin * (0.5 + 0.4 * np.sin(5 * synth.tt(n))), spin * (0.5 - 0.4 * np.sin(5 * synth.tt(n)))]) * synth.env(n, [(0, 0.3), (4.5, 1), (4.8, 0)]), 20.5, 0.30)
    for t in (28.25, 29.375, 30.5, 31.6):                                      # four waves of rockets over Rome
        bed(t, t + 1.8, 500, 7000, 0.40, [(0, 0), (0.12, 1), (1.8, 0)], 0.5)
    sparks(34.1, 40.4, 45, 0.16)
    bed(40.5, 44.78, 120, 1500, 0.10, [(0, 0), (0.3, 1), (4.2, 1), (4.28, 0)])
    bed(48.5, 57.0, 200, 1200, 0.05)                                           # evening wind
    n = synth.ns(1.95)                                                         # the fuse runs round the mouth, and round the listener
    a = np.linspace(0, 2 * np.pi, n)
    fizz = synth.bp(synth.white(g, n), 1800, 9000) + 2 * synth.crackle(g, n, 150, 2000, 9000, 0.004)
    put(track, synth.pan(synth.norm(fizz), -np.sin(a)) * synth.env(n, [(0, 0.6), (1.9, 1), (1.95, 0)]), 57.0, 0.16)
    n = synth.ns(3.3)                                                          # the climb: wind and the whistle of the shell
    t = synth.tt(n)
    f = 1150 - 620 * (t / 3.3) ** 0.7 + 14 * np.sin(2 * np.pi * 6.5 * t)
    put(track, (0.6 * np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.2 * np.sin(4 * np.pi * np.cumsum(f) / SR)) * synth.env(n, [(0, 0), (0.1, 1), (2.8, 0.7), (3.25, 0)]), 60.0, 0.13)
    bed(60.0, 63.25, 150, 2400, 0.30, [(0, 0.5), (0.8, 1), (3.0, 0.35), (3.25, 0)])
    sparks(67.9, 72.2, 260, 0.26, 1500, 11000)                                 # the gold rain crackles
    bed(74.8, 77.0, 900, 9000, 0.16, None, 0.4)
    bed(83.2, 95.0, 200, 1600, 0.035)                                          # the quiet river
    bed(95.0, 97.6, 200, 4000, 0.22, [(0, 0), (0.9, 1), (2.6, 0)])             # the air thins out
    sparks(109.5, 112.9, 420, 0.26, 2200, 12000)                               # the sparkler
    n = synth.ns(6.6)
    t = synth.tt(n)
    put(track, np.sin(2 * np.pi * 4300 * t) * np.clip(np.sin(2 * np.pi * 21 * t), 0, 1) * (np.sin(2 * np.pi * 1.1 * t) > 0.1) * synth.env(n, [(0, 0), (1, 1), (5.4, 1), (6.4, 0)]), 109.5, 0.018, 0.5)


def _beat(track):
    for t in range(0, 10):
        put(track, heart(0.9), t, 0.55)
        put(track, heart(0.6), t + 0.24, 0.55)
    for s in FILM["shots"]:
        for b in s.get("beats", []):
            put(track, heart(1.0), b, 1.0)
            put(track, heart(0.65), b + 0.24, 1.0)
    put(track, heart(0.9), 115.0, 0.55)
    put(track, heart(0.6), 115.24, 0.55)


def _music(track):
    dry = np.zeros((2, N))
    g = synth.rng("music")

    def pad(t0, t1, names, level, bright=900):
        n = synth.ns(t1 - t0 + 0.6)
        for k, (a, o) in enumerate(names):
            f = note(a, o) * (1 + 0.002 * synth.wander(g, n, 3))
            put(dry, synth.lp(synth.harm(f, 14, 1.35, g, 5000), bright) * synth.env(n, [(0, 0), (min(0.5, (t1 - t0) / 3), 1), (t1 - t0, 0.85), (t1 - t0 + 0.6, 0)]), t0, level / len(names), (-1) ** k * 0.35)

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


def _gate(windows, close=0.05):
    """1 outside the windows, 0 inside; shut when a window begins, open again within 4 ms at its end."""
    gate, t = np.ones(N), np.arange(N) / SR
    for a, b in windows:
        gate *= 1 - np.clip((t - a) / close + 1, 0, 1) * np.clip((b - t) / 0.004, 0, 1)
    return gate


def stems() -> dict[str, np.ndarray]:
    out, gate = {}, _gate(QUIET)
    for name, make in (("hits", _hits), ("texture", _texture), ("beat", _beat), ("music", _music)):
        track = np.zeros((2, N))
        make(track)
        out[name] = track if name == "beat" else track * gate
    room = synth.impulse_response("air", 1.9, 0.25, 0.05, [(0.11, 0.3), (0.19, 0.22)], 0.5)
    out["hits"] = (out["hits"] + 0.35 * synth.convolve(out["hits"], room)) * gate           # no echo hangs into a written silence
    return out


def mix(stem: dict[str, np.ndarray], voice: np.ndarray | None = None) -> np.ndarray:
    x = 0.95 * stem["hits"] + 0.8 * stem["texture"] + 0.9 * stem["beat"] + 0.62 * stem["music"]
    g = synth.rng("room")
    x = x + 0.0011 * synth.wide(g, lambda q: synth.bp(synth.coloured(q, N, 1.2), 90, 2500))          # a room, so that silence does not sound like a broken file
    x = x * _gate(DEAD)
    if voice is not None:
        level = np.sqrt(synth.lp(np.maximum(voice ** 2, 0).sum(0), 4, 1).clip(0))
        x = x / (1 + 1.6 * np.clip(level / 0.05, 0, 1)) + voice
    for _ in range(3):                                                        # the limiter lowers the loudness, so correct it a few times
        x = x * synth.db(-14.0 - synth.loudness(x))
        x = x * synth.limiter_gain(x)
    return synth.fade(x, 0.0, 0.004)
