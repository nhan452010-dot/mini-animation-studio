"""Fireworks kit. The three functions keep their names, arguments and meaning.

    segments(cues, t, shutter)  what glows, as streaks in the world
    lights(cues, t)             the same fire as a few lamps, to light the world, the smoke and the people
    puffs(cues, t)              the smoke it leaves

`cues` are the "pyro" entries of a shot, t is the film second, shutter the open time in seconds. Every state is a closed formula of t and the seed of the cue:
nothing is kept between frames, so frames can be rendered in any order, on any machine.

Keys of a cue. All kinds: kind, t (starts), pos [x, y, z] or path (the keys of a spark, or "spark" for the one spark), power (light), size (radius of a streak, m), colour (name of
palette.SALTS or [r, g, b]; without it the fire is hot metal of `kelvin`), wind [1.2, .3, 0] (m/s; indoors write [0, 0, 0]), seed. In brackets: the value if the key is missing.
    shell      radius (m), stars [220], life [2.6 s], drag [1.7], sink and settle (how heavy stars rain down), disorder [.25], spread [.05], ring (flat ring, 0 to 1),
               to and change [.5] (second colour and when), glitter (0 to 1), pistil {radius, colour, stars …} (a small shell in its heart), tail [.35 s], nodes [12],
               tailPower [.55], sparks and speckle [true], smoke [16 puffs], smokiness [1]
               grains {} : the trail is no smooth line but thousands of single glowing grains, for a camera near or inside the shell. Keys: near [6000 grains for a trail 60 m away],
               scatter [1.6 m/s], grain [.03 m], metal [.06: share that burns white and gold], short [2.4: smaller = longer trail],
               pale [1: how white a young grain is; .15 for a shell seen from outside, else its colour washes out]. Costs about 10 s a picture at full size with 1,000 stars
               Optional style selects a shell pattern. Choose peony (no tail), chrysanthemum, willow, kamuro, palm, crossette (four-way split), strobe, pistil.
               Explicit keys override style defaults. A shell's charge scales with radius and power. Stars and nodes distribute that charge.
    Sampling references are 400 sparks per blast, 400 per second for jets, 26 per cracker. A small flash scales with radius, a weak jet with speed squared.
    A downward curtain scales with span above 50 m. Increasing count, rate or sparks redistributes this charge.
    flowers    count, radius, colours, each [.12 of the radius], stars [46], seconds [.8]: small shells that open inside a large one ("a thousand wheels"). grains as above
    dust       t1, radius, colours (from the edge to the heart), spacing [6 m], range [90 m], glints [.15], grow [.3 s], sink [6]: single sparks that stand in the air round the
               camera, for a flight through a burst. They light nothing. Weak power
    comet      to [x, y, z], seconds, tail [.8 s], wobble [0]            one body that climbs and leaves sparks
               grains (sparks a second, about 5,000) : the trail is single sparks too; grain [.022 m], scatter [2 m/s], tailPower [1]
    girandola  t1, count, width, height, fan [55 degrees], waves [1], grow (size of the first wave, the last one is 1) [1], seconds [1.7], tail [.9]
    fountain   t1, rate (sparks a second), life [.8], speed [6 m/s], dir [0, 0, 1], cone [25 degrees], spin (turns a second), along [x, y, z] (a curtain from pos to there),
               drag [1.8], windy [1], floor (height where sparks bounce), streak (s, longer lines), uneven [0 to 1: many faint sparks, a few that blaze]
    blast      count [400], speed, life [1.6], drag [1.4], push [0, 0, .6], flash [.09 s], radius of the flash [.6 m], smoke [0]
    mine       as blast, default push [0, 0, 3] for a single upshot
    waterfall  as fountain along a line, default dir [0, 0, -1], streak [.12 s] for downward curtains
    crackers   t1, count, along, sparks [26], speed [9]
    flame      t1, width, height, rate [90], life [.5], grow [.3 s], snuff (goes out within .03 s), whole (complete at t and gone at t1, for an instant colour change)
"""
import numpy as np

from film.types import Light, Puffs, Segments

from .kinds import KINDS


def segments(cues: list[dict], t: float, shutter: float = 1 / 60) -> Segments:
    return Segments.join([KINDS[c["kind"]].segments(c, t, shutter) for c in cues])


def lights(cues: list[dict], t: float) -> list[Light]:
    out = [light for c in cues for light in KINDS[c["kind"]].lights(c, t)]
    return [light for light in out if float(np.max(light.rgb)) > 1e-9]


def puffs(cues: list[dict], t: float) -> Puffs:
    parts = [p for c in cues if (p := KINDS[c["kind"]].puffs(c, t)) is not None and len(p.r)]
    if not parts:
        return Puffs(np.zeros((0, 3)), np.zeros(0), np.zeros(0), np.zeros(0))
    return Puffs(*(np.concatenate([getattr(p, k) for p in parts]) for k in ("pos", "r", "density", "seed")))
