"""Chase at ankle height through the court at Lin'an."""
import numpy as np

from film import Light, Segments, camera_at, shot, spark_at
from kits import world
from kits.pyro import api as pyro
from s06_fire import filings
from s06_hall import GOLD, RED, STONE, WOOD, dais, materials

S = shot("S06")
JET, = S["pyro"]
SEAT = (0, 32.2, .54)
STEPS = (28.16, 28.64, 29.15)
LAMPS = np.array([(x, y, 3.22 + .24 * np.sin(y + x)) for y in np.arange(2, 34, 4) for x in (-3., -1., 1., 3.)])


def build(scene):
    from realkit import bl, geo
    scene.cycles.max_bounces = 1
    scene.cycles.diffuse_bounces = 0
    scene.cycles.use_light_tree = True
    m = materials()
    g = geo.Geo()
    g.merge(dais(), geo.xform(t=SEAT))
    g.add(*geo.box(17, 51, .1, center=(0, 15, -.05)), mat=STONE)
    g.add(*geo.box(17, 51, .1, center=(0, 15, 7.45)), mat=WOOD)
    for j, y in enumerate(STEPS):
        g.add(*geo.box(7, 9, .18, center=(0, y + 4.5, .09 + .18 * j), bevel=.012), mat=STONE)
    for j in range(8):
        y = 1 + j * 4.1
        g.add(*geo.box(11, .4, .54, center=(0, y, 5.65)), mat=WOOD)
        for side in (-1, 1):
            x = 3.65 * side
            at = y + side * 1.05
            g.add(*geo.tube([(x, at, 0), (x, at, 7.4)], .35, 32), mat=RED)
    g.add(*geo.box(3.8, 2.6, .08, center=(0, 12.9, .74)), mat=WOOD)
    for x in (-1.78, 1.78):
        for y in (11.72, 14.1):
            g.add(*geo.box(.115, .115, .7, center=(x, y, .35)), mat=WOOD)
    g.add(*geo.box(3.8, .02, .51, center=(0, 11.59, .53)), mat=RED)
    bl.obj("palace", bl.mesh("hall", g, m, smooth=False))
    paper = bl.material("red paper", lambda n: n.out(n.bsdf("emit", (3., .23, .028, 1), 1.)))
    v, f = geo.icosphere(2)
    bulbs = geo.Geo()
    for p in LAMPS:
        bulbs.add(v * [.26, .26, .35] + p, f)
    bl.obj("lanterns", bl.mesh("globes", bulbs, [paper]), lightgroup="own")
    tube = geo.Geo()
    tube.add(*geo.tube([(-.117, 0, 0), (.015, 0, 0)], .032, 24), mat=GOLD)
    rat = bl.obj("rat", bl.mesh("tube", tube, m))

    def update(t):
        rat.location = spark_at(S, t)["pos"]
        rat.rotation_euler.z = t * JET["spin"] * 2 * np.pi

    return update


def prepare(size, quality):
    pass


def frame(t, size, quality):
    cam = camera_at(S, t)
    rat = spark_at(S, t)["pos"]
    lamps = [Light(p, np.array([3., .72, .15]), .52) for p in sorted(LAMPS, key=lambda p: abs(p[1] - cam.pos[1]))[:8]]
    fire = Light(rat + [0, 0, .041], np.array([.32, .134, .036]), .064)
    view = world.traced("s06", build, cam, size, [fire, *lamps], S["look"], t, spp={"look": 4, "draft": 8, "final": 16}[quality], shine=True)
    sparks = Segments.join([pyro.segments(S["pyro"], t, .005), filings(JET, t, cam.pos, .005)])
    height = np.searchsorted(STEPS, sparks.a[:, 1]) * .18
    for p in (sparks.a, sparks.b):
        p[:, 2] = np.maximum(p[:, 2], height + .002)
    sparks.one = np.ones(len(sparks.r), np.uint8)
    move = tuple(camera_at(S, t + dt) for dt in (-1/240, 1/240))
    return world.finish(S, t, cam, view, sparks, [fire], move=move)
