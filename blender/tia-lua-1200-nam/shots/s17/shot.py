"""S17: 800 metres in silence. The worked example of a real shot: read it before you build your own.

A real shot has two functions: prepare(size, quality) does once what is slow, frame(t, size, quality) returns one picture as film.Frame.
Camera, fire and look come from shot.json; nothing here repeats those numbers."""
import numpy as np

from film import camera_at, sample, shot
from kits import world
from kits.pyro import api as pyro

S = shot("S17")
MIDDLE = 0.5 * (S["t0"] + S["t1"])
SAMPLES = {"look": 24, "draft": 48, "final": 128}
BANK, FAR_BANK = -1290.0, -770.0                       # the river lies between these y


def river_y(x):
    """The two banks at x: the river bends."""
    bend = 90 * np.sin(x / 520.0 + 0.6) + 34 * np.sin(x / 190.0)
    return BANK + bend, FAR_BANK + 0.8 * bend


def height(x, y):
    """The valley: a dark hill under the camera, the river, a plain with a village, ridges behind."""
    from realkit.geo import fbm, smooth
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = lambda s, o: fbm(np.stack([x / s + o, y / s - o, 0 * x + 0.37 * o], -1), 4)
    a, b = river_y(x)
    shore = np.maximum(a - y, y - b)                                              # > 0 on land
    land = 1.6 + 3 * n(120, 3.1) + smooth(0, 500, y - b) * 10
    near = smooth(0, 640, a - y) * (78 + 34 * n(260, 5.7))
    far = smooth(900, 2600, y) * (300 + 420 * n(1500, 2.4)) + smooth(3000, 7000, y) * (500 + 900 * n(3800, 8.8)) + smooth(700, 1900, np.abs(x)) * smooth(-900, 300, y) * (150 + 240 * n(900, 6.1))
    return np.where(shore > 0, (land + near + np.maximum(far, 0)) * smooth(0, 26, shore) + 0.2, -3.0)


def build(scene):
    """The place: ground, woods, a village with a few lit windows, the river. Runs inside Blender."""
    from realkit import bl, geo, ground, trees
    rng = np.random.default_rng(17)
    cam = np.array(S["camera"][0]["pos"], float)
    bl.obj("ground", ground.mesh("ground", "meadow", height, cam, half=0.62, level=0.0, near=30, far=16000, na=700, nr=900))
    bark = trees.materials(bl)
    low = [bl.mesh(f"tree{i}", trees.tree(seed, h=h, leaves=1500, leaf=0.34), trees.slots(bark)) for i, (seed, h) in enumerate(((4, 9), (7, 11), (19, 13)))]
    x, y = rng.uniform(-1900, 1900, 220000), rng.uniform(-1940, 3200, 220000)
    clump = geo.fbm(np.stack([x / 170, y / 170, 0 * x], -1), 4)
    z = height(x, y)
    a, b = river_y(x)
    plain = (y > b) & (y < b + 620)                                              # fields and houses, few trees
    keep = (clump > np.where(plain, 0.16, -0.22)) & (z > 1.0) & (np.abs(x) < 80 + 0.64 * (y + 1960)) & (y > -1900) & ((y > b) | (np.abs(x) > 0.20 * (y + 1960)))      # the slope before the lens stays open in the middle: the river has to be seen
    x, y, z = (v[keep][:90000] for v in (x, y, z))
    bl.instancer("woods", low, np.stack([x, y, z - 0.3], 1), rng.integers(0, 3, len(x)), M=ground.upright(rng, len(x), rng.uniform(0.8, 1.5, len(x)), 0.1))
    wall = bl.material("wall", lambda n: n.out(n.principled(Base_Color=(0.30, 0.27, 0.23, 1), Roughness=0.9)))
    roof = bl.material("roof", lambda n: n.out(n.principled(Base_Color=(0.055, 0.052, 0.055, 1), Roughness=0.7)))
    lit = bl.material("lit", lambda n: n.out(n.bsdf("emit", (1.0, 0.52, 0.20, 1), 1.0)))
    homes = []
    for i in range(4):
        w, d, h = rng.uniform(7, 12), rng.uniform(6, 8), rng.uniform(3, 5)
        g = geo.Geo()
        v = np.array([(-w, -d, 0), (w, -d, 0), (w, d, 0), (-w, d, 0), (-w, -d, h), (w, -d, h), (w, d, h), (-w, d, h)], float) / [2, 2, 1]
        g.add(v, quads=np.array([(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]), mat=0)
        e, r = 0.6, 0.42 * d
        g.add(np.array([(-w / 2 - e, -d / 2 - e, h - .2), (w / 2 + e, -d / 2 - e, h - .2), (w / 2 + e, 0, h + r), (-w / 2 - e, 0, h + r), (w / 2 + e, d / 2 + e, h - .2), (-w / 2 - e, d / 2 + e, h - .2)]),
              quads=np.array([(0, 1, 2, 3), (3, 2, 4, 5)]), mat=1)
        for u in rng.uniform(-0.38, 0.38, 2) * w:
            g.add(np.array([(u - .5, -d / 2 - .03, 1), (u + .5, -d / 2 - .03, 1), (u + .5, -d / 2 - .03, 2.3), (u - .5, -d / 2 - .03, 2.3)]), quads=np.array([(0, 1, 2, 3)]), mat=2)
        homes.append(bl.mesh(f"home{i}", g, [wall, roof, lit], smooth=False))
    x, y = rng.normal(0, 620, 2200), FAR_BANK + 40 + np.abs(rng.normal(0, 330, 2200))
    x, y = (v[(y > river_y(x)[1] + 22)][:1100] for v in (x, y))
    village = bl.instancer("village", homes, np.stack([x, y, height(x, y) - 0.2], 1), rng.integers(0, 4, len(x)), M=ground.upright(rng, len(x), np.ones(len(x)) * 1.25))
    village.lightgroup = "own"
    world.river([(-5000, -1700), (5000, -1700), (5000, -500), (-5000, -500)])


def plates(size, quality):
    places = world.lamps(S["pyro"], S["t0"], S["t1"], 3)
    return world.plates("s17", build, camera_at(S, MIDDLE), size, places, heart=(0, -900, 0), spp=SAMPLES[quality])


def prepare(size, quality):
    plates(size, quality)


_plates = {}


def frame(t, size, quality):
    if size not in _plates:
        _plates[size] = plates(size, quality)
    lights = pyro.lights(S["pyro"], t)
    cam = camera_at(S, t)
    still = _plates[size].cam
    here = type(cam)(still.pos, cam.right, cam.up, cam.forward, cam.vfov / (1 + 0.03 * sample([S["t0"], S["t1"]], [-1, 1], t)))      # 60 m closer to a hill 1 km away: a slow zoom does the same
    view = world.relit(_plates[size], lights, here, S["look"], own=4.0)
    return world.finish(S, t, here, view, pyro.segments(S["pyro"], t), lights, pyro.puffs(S["pyro"], t))
