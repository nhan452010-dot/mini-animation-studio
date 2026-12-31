"""The valley of shots 16 to 18: a river between a dark hill and a plain with a village, woods, mountains all round. It can be seen from every side and from above.

    world.plates("valley", valley.build, cam, size, places)      or world.traced(...)
    valley.lanterns(t)                                            the lanterns of the feast as sparks for world.finish(), so that they do not get lost far away
    valley.height(x, y)                                           the ground, for cameras and people that must stand on it

x to the right, y to the north. The river runs from west to east round y = -1400, its water has the height 0. The village stands north of it, on the plain where the crowd is.
Windows, lanterns on the bank and floating lanterns shine by themselves: light group "own"."""
from functools import lru_cache

import numpy as np

from film.types import Segments

BANK, FAR_BANK = -2050.0, -770.0                       # the river lies between these y: as wide as a lake, so that a shell and its mirror image fit into one picture


def river_y(x):
    """The two banks at x: the river bends."""
    bend = 90 * np.sin(x / 520.0 + 0.6) + 34 * np.sin(x / 190.0)
    return BANK + bend, FAR_BANK + 0.8 * bend


def height(x, y):
    from .api import _realkit
    _realkit()                                                                    # the lanterns ask for the ground even when the plates come from the disk
    from realkit.geo import fbm, smooth
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = lambda s, o: fbm(np.stack([x / s + o, y / s - o, 0 * x + 0.37 * o], -1), 4)
    a, b = river_y(x)
    shore = np.maximum(a - y, y - b)                                              # > 0 on land
    land = 1.6 + 3 * n(120, 3.1) + smooth(0, 500, y - b) * 10
    near = smooth(0, 640, a - y) * (78 + 34 * n(260, 5.7))
    far = smooth(900, 2600, y) * (300 + 420 * n(1500, 2.4)) + smooth(3000, 7000, y) * (500 + 900 * n(3800, 8.8)) + smooth(700, 1900, np.abs(x)) * smooth(-900, 300, y) * (150 + 240 * n(900, 6.1))
    ring = smooth(2400, 6000, np.abs(x)) * (420 + 760 * n(2600, 4.4)) * smooth(0, 700, shore) + smooth(1500, 5000, a - y) * (260 + 620 * n(2400, 7.3))
    return np.where(shore > 0, (land + near + np.maximum(far, 0) + np.maximum(ring, 0)) * smooth(0, 26, shore) + 0.2, -3.0)


def _houses(bl, geo, rng):
    wall = bl.material("wall", lambda n: n.out(n.principled(Base_Color=(0.30, 0.27, 0.23, 1), Roughness=0.9)))
    roof = bl.material("roof", lambda n: n.out(n.principled(Base_Color=(0.085, 0.062, 0.055, 1), Roughness=0.7)))
    lit = bl.material("lit", lambda n: n.out(n.bsdf("emit", (1.0, 0.52, 0.20, 1), 1.0)))
    out = []
    for _ in range(6):
        w, d, h = rng.uniform(7, 12), rng.uniform(6, 8), rng.uniform(3, 5)
        g = geo.Geo()
        v = np.array([(-w, -d, 0), (w, -d, 0), (w, d, 0), (-w, d, 0), (-w, -d, h), (w, -d, h), (w, d, h), (-w, d, h)], float) / [2, 2, 1]
        g.add(v, quads=np.array([(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]), mat=0)
        e, r = 0.6, 0.42 * d
        g.add(np.array([(-w / 2 - e, -d / 2 - e, h - .2), (w / 2 + e, -d / 2 - e, h - .2), (w / 2 + e, 0, h + r), (-w / 2 - e, 0, h + r), (w / 2 + e, d / 2 + e, h - .2), (-w / 2 - e, d / 2 + e, h - .2)]),
              quads=np.array([(0, 1, 2, 3), (3, 2, 4, 5)]), mat=1)
        for u in rng.uniform(-0.38, 0.38, 4) * w:                                # windows to the river and to the back
            s = rng.choice([-1, 1], p=[0.7, 0.3])
            y = s * (d / 2 + .03)
            q = np.array([(u - .5, y, 1), (u + .5, y, 1), (u + .5, y, 2.3), (u - .5, y, 2.3)])
            g.add(q[::-1] if s > 0 else q, quads=np.array([(0, 1, 2, 3)]), mat=2)
        x = w / 2 + .03                                                          # one in each gable
        for s in (-1, 1):
            q = np.array([(s * x, -.6, 1), (s * x, .6, 1), (s * x, .6, 2.3), (s * x, -.6, 2.3)])
            g.add(q if s > 0 else q[::-1], quads=np.array([(0, 1, 2, 3)]), mat=2)
        out.append(bl.mesh(f"home{len(out)}", g, [wall, roof, lit], smooth=False))
    return out


def _lantern(bl, geo):
    paper = bl.material("paper", lambda n: n.out(n.bsdf("emit", (1.0, 0.36, 0.09, 1), 1.0)))
    r, g = 0.45, geo.Geo()
    v = np.array([(-r, -r, 0), (r, -r, 0), (r, r, 0), (-r, r, 0), (-r, -r, 1), (r, -r, 1), (r, r, 1), (-r, r, 1)], float)
    g.add(v, quads=np.array([(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)]))
    return bl.mesh("lantern", g, [paper], smooth=False)


def _feast():
    """The feast: three rows of lanterns along the bank, and hundreds that float on the river. The water stays open where S17 flies, so that the shell can be seen in it."""
    rng = np.random.default_rng(71)
    x = np.linspace(-1500, 1500, 620) + rng.normal(0, 1.5, 620)
    y = river_y(x)[1] + 14 + 5 * rng.integers(0, 3, len(x))
    bank = np.stack([x, y, height(x, y) + rng.uniform(1.8, 2.6, len(x))], 1)
    x = np.concatenate([rng.normal(-40, 420, 3200), rng.uniform(-2600, 2600, 2400)])
    south, north = river_y(x)
    y = south + (north - south) * rng.uniform(0.05, 0.95, len(x))
    swim = np.stack([x, y, 0 * x + 0.02], 1)[np.abs(x + 60) > 26]
    return np.concatenate([bank, swim]), rng.uniform(0.7, 1.1, len(bank) + len(swim))


@lru_cache(1)
def _points():
    spots, scale = _feast()
    return spots + np.stack([0 * scale, 0 * scale, 0.5 * scale], 1), scale


def lanterns(t: float, power: float = 5.0) -> Segments:
    """The same lanterns as points of light, for finish(): from far away a traced lantern is smaller than a pixel and gets lost. They flicker a little."""
    p, scale = _points()
    i = np.arange(len(p))
    flame = 1 + 0.16 * np.sin(9.1 * t + 2.4 * i) + 0.10 * np.sin(17.3 * t + 5.1 * i)
    return Segments(p, p + [0, 0, 1e-3], np.array([1.0, 0.40, 0.10]) * (power * scale ** 2 * flame)[:, None], 0.4 * scale)


def build(scene):
    """The place. Runs inside Blender."""
    from realkit import bl, geo, ground, trees
    from . import api as world
    rng = np.random.default_rng(17)
    bl.obj("ground", ground.mesh("ground", "meadow", height, (0.0, -900.0, 0.0), level=0.0, near=8, far=18000, na=1500, nr=900))
    bark = trees.materials(bl)
    low = [bl.mesh(f"tree{i}", trees.tree(seed, h=h, leaves=1500, leaf=0.34), trees.slots(bark)) for i, (seed, h) in enumerate(((4, 9), (7, 11), (19, 13)))]
    x, y = rng.uniform(-3000, 3000, 420000), rng.uniform(-2600, 3000, 420000)
    clump = geo.fbm(np.stack([x / 170, y / 170, 0 * x], -1), 4)
    z = height(x, y)
    a, b = river_y(x)
    plain = (y > b) & (y < b + 620) & (np.abs(x) < 1700)                          # fields and houses, few trees
    lane = (np.abs(x + 45) < 26) & (y > b) & (y < b + 330)                        # the flight of S17 comes low over the bank here
    keep = (clump > np.where(plain, 0.16, -0.20)) & (z > 1.0) & ~lane
    x, y, z = (v[keep][:170000] for v in (x, y, z))
    bl.instancer("woods", low, np.stack([x, y, z - 0.3], 1), rng.integers(0, 3, len(x)), M=ground.upright(rng, len(x), rng.uniform(0.8, 1.5, len(x)), 0.1))
    x, y = rng.normal(0, 620, 3000), FAR_BANK + 40 + np.abs(rng.normal(0, 330, 3000))
    ok = y > river_y(x)[1] + 22
    x, y = x[ok][:1500], y[ok][:1500]
    turn = ground.upright(rng, len(x), np.ones(len(x)) * 1.25)
    bl.instancer("village", _houses(bl, geo, rng), np.stack([x, y, height(x, y) - 0.2], 1), rng.integers(0, 6, len(x)), M=turn).lightgroup = "own"
    spots, scale = _feast()
    bl.instancer("lanterns", [_lantern(bl, geo)], spots, np.zeros(len(spots), int), M=ground.upright(rng, len(spots), scale)).lightgroup = "own"
    world.river([(-9000, -2700), (9000, -2700), (9000, -400), (-9000, -400)])
