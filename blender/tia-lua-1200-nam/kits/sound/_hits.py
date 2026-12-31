"""Direct waves follow the edit. Only the giant shell switches to the distant listener."""

import numpy as np

from film import FILM, shot

from ._common import SR, note, put, synth

METALS = (note("D", 3), note("A", 3), note("F", 4))
SPEED = 343.0


def boom(name, size=1.0, dark=1.0, seconds=2.6):
    """A 2 ms fracture, a collapsing pressure wave and a moving band of air."""
    g = synth.rng(name)
    n = synth.ns(seconds * (0.5 + 0.5 * size))
    t = synth.tt(n)
    scale = size ** 0.65
    root = 46 if name == "mortar" else 78 / size ** 0.34
    pitch = root * (1 + 1.28 * np.exp(-t / (0.024 * scale))) * g.uniform(0.98, 1.02)
    phase = 2 * np.pi * np.cumsum(pitch) / SR
    # The upper skin remains audible when the fundamental vanishes on a phone.
    skin = (4 if name == "mortar" else 3) * phase + 0.4 * np.sin(45 * t)
    wave = np.sin(phase) + (0.71 if name == "mortar" else 0.53) * np.sin(skin) * np.exp(-t / (0.25 * scale))
    wave *= synth.perc(n, 0.002, 1.36 * scale)
    cutoff = 240 + 6800 / dark * synth.perc(n, 0.009 * scale, 0.32 * scale)
    air = synth.svf(synth.hp(synth.coloured(g, n, 0.8), 80), cutoff)
    wave += (0.45 if name == "mortar" else 1.25) * air * synth.perc(n, 0.004, 1.9 * scale)
    # Leave the upper octave free for each new fracture even 50 ms into the previous shell.
    if name.startswith(("S20-", "S21-")):
        wave = synth.lp(wave, 3400, 4)
        wave *= np.exp(-t / 0.135)
    snap = synth.norm(synth.grain(g, 0.002, 1600, max(2400, 14000 / dark)))
    wave = np.tanh(wave)
    wave[:len(snap)] += (1.5 if name.startswith("S21-") else 1.13) * snap
    return synth.fade(wave, 0.00008, 0.018)


def _strike(track, name, t, level, size, pan, dark=1, tone=None, distance=0):
    g = synth.rng("hills" + name)
    wave = boom(name, size, dark)
    if tone:
        ring = synth.modes(g, len(wave) / SR, [tone, 2 * tone, 3.02 * tone, 5.4 * tone], [1.8, 1.1, 0.5, 0.27], [1, 0.38, 0.2, 0.1])
        wave = 0.78 * wave + 0.53 * ring
    if name.startswith("S12-"):
        wave = np.tanh(1.55 * wave)
    # Match the first 200 ms so the take with the biggest random crest doesn't win.
    power = synth.short_loudness(synth.pan(wave[:SR // 5], pan), 0.2)[0]
    wave *= synth.db(level - power)
    put(track, wave, t, pan=pan)

    if distance:
        put(track, synth.lp(wave, 650 / dark), t + distance / SPEED, 0.75, pan * 0.5)

    # Each bank returns a dull, differently scattered copy, even on simultaneous launches.
    delays = (1.1, 1.9) if name == "valley" else g.uniform([0.045, 0.16], [0.12, 0.32]) * size
    for side, delay in zip((-1, 1), delays):
        low = synth.lp(wave, g.uniform(430, 1050) / dark)
        scatter = synth.lp(synth.coloured(g, len(wave), 1.3), 550) * synth.perc(len(wave), 0.064, size * 1.5)
        reply = low + 0.8 * synth.norm(scatter, np.std(low[:SR // 5]))
        gain = 0.34 if name == "valley" else 0.17
        put(track, synth.fade(reply, 0.004, 0.04), t + delay, gain * g.uniform(0.7, 1.0), side * g.uniform(0.4, 0.8))


def _crackers(track, cue):
    g = synth.rng("lane")
    # Paper strings burn in groups with small dead patches between knots.
    n = cue["count"]
    gaps = g.exponential(1, n - 1)
    gaps[::9] += 4
    times = np.r_[0, gaps.cumsum()] / gaps.sum()
    start = shot("S05")["t0"]
    for i, t in enumerate(start + times * (cue["t1"] - start)):
        snap = boom(f"paper{i}", g.uniform(0.11, 0.24), 0.85, 0.28)
        put(track, snap, t, g.uniform(0.065, 0.19), g.uniform(-0.68, 0.68))


def hits(track):
    for s in FILM["shots"]:
        sid = s["id"]
        cues = [c for c in s.get("pyro", []) if c["kind"] in ("blast", "shell")]
        for i, cue in enumerate(cues):
            t = cue["t"]
            name = f"{sid}-{cue['seed']}"
            pan = np.clip(cue["pos"][0] / 180, -0.68, 0.68)
            if sid == "S03":
                _strike(track, name, t, -9.75 if not i else -15, 1.35, -0.18 * i)
            elif sid == "S07":
                _strike(track, name, t, -17, 0.83, 0, 1.8)
            elif sid == "S10":
                distance = np.linalg.norm(np.subtract(cue["pos"], s["camera"][0]["pos"]))
                # Five shells lead and recede. The ones that fill the wide picture sound as far away as the last of them.
                far = min(i, 4)
                _strike(track, name, t, -19 - far * 0.55 - (i > 4), 1.6, pan, 1.7 + far * 0.95, distance=distance)
            elif sid == "S11":
                # Stop the metal tail at black, so it cannot return under the drop.
                end = round(s["black"][0][0] * SR)
                _strike(track[:, :end], name, t, -15.2, 0.62, 0.18 * (i - 1), tone=METALS[i])
            elif sid == "S12":
                level = -14.45 if i == 0 else -17 - 5 * (i >= 3)
                _strike(track, name, t, level, 0.8, pan if i else 0, tone=METALS[i] if i < 3 else None)
            elif sid == "S15":
                _strike(track, "mortar", t, -10.75, 1.65, 0, 2)
            elif sid == "S17" and not i:
                # Seven layers, one burst, heard from the bank, 857.5 m away: there the crowd stands and the camera comes down. The flight breaks through the red layer at that moment.
                _strike(track, "valley", t + 857.5 / SPEED, -5, 2.85, 0, 1.55)
            elif sid in ("S20", "S21"):
                size = cue["radius"] / 110
                level = -20 if sid == "S20" else (-23.8 if i % 3 == 0 else -27)
                _strike(track, name, t, level, size, pan)
    _crackers(track, shot("S05")["pyro"][0])
    for event in shot("S19")["events"][:3]:
        t = event["t"]
        put(track, synth.modes(synth.rng(str(t)), 0.035, [1670, 4130], [0.022, 0.011], [1, 0.7]), t, 0.24)
