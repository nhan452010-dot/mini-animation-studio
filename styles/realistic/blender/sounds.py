"""Makes the background sounds that belong to the library: fire, wind, water, crickets, birds.

    python sounds.py fire wind --seconds 20 --out ../../../out/realistic/sound

Everything is synthesised here, so no recording and no licence is involved. The files are ordinary stereo WAVs; put
them in the `tracks` of an audio.json (kind "ambience") and mix them with `npm run audio -- mix`, which also brings
them to the right loudness and loops them.
"""

import argparse
from pathlib import Path

import numpy as np

from realkit.synth import bp, coloured, crackle, db, env, grain, hp, lp, norm, ns, resonate, rng, svf, tt, wander, white, wide, write_wav24


def fire(n, name="fire", size=0.35):
    """Burning wood: roar with flutter, hiss, crackle and now and then the snap of a log. size 0 is a campfire, 1 a house."""
    g = rng(name)

    def bed(gg):
        flutter = np.clip(1 + 0.38 * wander(gg, n, 9) + 0.22 * wander(gg, n, 22) + 0.2 * wander(gg, n, 0.9), 0.1, None)
        roar = norm(hp(coloured(gg, n, 1.25), 40 + 120 * (1 - size)))
        hiss = norm(bp(white(gg, n), 2500, 9000)) * np.clip(1 + wander(gg, n, 3), 0, None)
        return (roar * (0.35 + 0.6 * size) + 0.2 * hiss) * flutter

    y = norm(wide(g, lambda gg: lp(bed(gg), 5200, 1), 0.7)) * 0.5
    small, large = 10 + 60 * size, 2 + 8 * size
    y = y + 0.8 * np.stack(
        [norm(crackle(g, n, small, 1400, 8500, 0.0045, 1.25)) + 0.8 * norm(crackle(g, n, large, 300, 1600, 0.018, 1.4)) for _ in range(2)]
    )
    t = g.uniform(0.4, 1.4)
    while t < n / 48000 - 0.5:
        snap = resonate(
            np.pad(grain(g, 0.012, 300, 6000), (0, ns(0.3))),
            (g.uniform(180, 320), g.uniform(480, 800), g.uniform(1100, 1900)),
            (0.11, 0.07, 0.04),
            (1, 0.8, 0.6),
        )
        side, at = g.uniform(0.25, 0.75), ns(t)
        snap = norm(snap) * g.uniform(0.25, 0.7)
        y[:, at : at + len(snap)] += np.stack([snap * (1 - side), snap * side])
        t += g.uniform(0.5, 2.4)
    return y


def wind(n, name="wind"):
    """Wind through grass and leaves, in gusts that pass from left to right."""
    g = rng(name)
    gust, out = 0.5 + 0.5 * wander(g, n, 0.3), []
    for lag in (0, 0.45):
        now = np.interp(np.arange(n) - ns(lag), np.arange(n), gust)
        hiss = svf(hp(coloured(g, n, 0.5), 900), 2200 + 2600 * now, 0.6) * (0.22 + now**1.7)
        out.append(norm(hiss) + 0.8 * norm(bp(coloured(g, n, 1.0), 110, 750) * (0.35 + now)))
    return np.stack([out[0] + 0.3 * out[1], out[1] + 0.3 * out[0]])


def water(n, name="water"):
    """A calm bank: small waves lapping and single drops, over a soft wash."""
    g = rng(name)
    y = np.stack([norm(bp(coloured(g, n, 0.8), 250, 2400) * (0.5 + 0.4 * wander(g, n, 0.5))) * 0.3 for _ in range(2)])
    t = 0.1
    while t < n / 48000 - 0.8:
        d = g.uniform(0.25, 0.7)
        k = ns(d)
        f = env(k, [(0, g.uniform(280, 420)), (d * 0.4, g.uniform(500, 900)), (d, g.uniform(260, 380))])
        lap = svf(white(g, k), f, g.uniform(2.5, 5), "bp") * np.sin(np.pi * tt(k) / d) ** 2
        for _ in range(g.integers(1, 4)):  # bubbles: short tones that rise as the bubble closes
            b = ns(g.uniform(0.02, 0.06))
            at = g.integers(0, k - b)
            f0 = g.uniform(500, 1500)
            lap[at : at + b] += (
                np.max(np.abs(lap)) * 0.5 * np.sin(2 * np.pi * np.cumsum(f0 * (1 + 0.35 * np.linspace(0, 1, b))) / 48000) * np.hanning(b)
            )
        side, at = g.uniform(0.1, 0.9), ns(t)
        y[:, at : at + k] += np.stack([1 - side, side])[:, None] * norm(lap) * g.uniform(0.3, 1)
        t += g.uniform(0.12, 0.6)
    return y


def crickets(n, name="crickets"):
    """Evening field: five crickets at their own distance, pitch and rhythm."""
    g = rng(name)
    y = np.zeros((2, n))
    for _ in range(5):
        f, rate, side, level = g.uniform(3900, 5200), g.uniform(1.5, 2.6), g.uniform(0.05, 0.95), db(-g.uniform(0, 14))
        t = tt(n) + g.uniform(0, 1)
        phase = t * rate % 1
        chirp = np.where(phase < 0.32, np.sqrt(np.abs(np.sin(np.pi * phase / 0.32))), 0) * np.sin(np.pi * (t * rate * 9.4 % 1)) ** 2
        y += np.stack([1 - side, side])[:, None] * level * chirp * np.sin(2 * np.pi * f * t) * (0.8 + 0.2 * wander(g, n, 0.4))
    return y


def birds(n, name="birds"):
    """Morning: single small birds answering each other, never a dense choir."""
    g = rng(name)
    y = np.zeros((2, n))
    t = 0.3
    while t < n / 48000 - 1.5:
        base, side, level = g.uniform(2700, 4800), g.uniform(0.08, 0.92), db(-g.uniform(0, 12))
        at = t
        for _ in range(g.integers(2, 7)):
            d = g.uniform(0.04, 0.13)
            k = ns(d)
            x = np.linspace(0, 1, k)
            f = base * (1 + g.uniform(-0.18, 0.18) + g.uniform(-0.25, 0.25) * x + 0.05 * np.sin(2 * np.pi * g.uniform(1, 4) * x))
            y[:, ns(at) : ns(at) + k] += (
                np.stack([1 - side, side])[:, None] * level * np.sin(2 * np.pi * np.cumsum(f) / 48000) * np.sin(np.pi * x) ** 1.3
            )
            at += d + g.uniform(0.03, 0.11)
        t = at + g.uniform(0.3, 1.6)
    return y + 0.15 * np.roll(lp(y, 3000), ns(0.09), axis=-1)


SOUNDS = {
    "fire": lambda n: fire(n, "fire", 0.1),
    "house-fire": lambda n: fire(n, "house-fire", 1.0),
    "wind": wind,
    "water": water,
    "crickets": crickets,
    "birds": birds,
}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("names", nargs="+", choices=SOUNDS)
    p.add_argument("--seconds", type=float, default=20)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for name in a.names:
        path = a.out / f"{name}.wav"
        write_wav24(str(path), norm(SOUNDS[name](ns(a.seconds)), 0.7))
        print(path)


if __name__ == "__main__":
    main()
