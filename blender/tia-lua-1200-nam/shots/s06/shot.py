"""Chase at ankle height through the court at Lin'an."""
import sys
from functools import lru_cache

import cv2
import numpy as np

from film import HERE, Puffs, path_at, Light, Segments, camera_at, lens_at, shot, spark_at
from kits import world
from kits.look import api as look
from kits.look.sweep import smear, sweep
from kits.pyro import api as pyro
from kits.world import people
from s06_feast import banquet, bays
from s06_fire import filings
from s06_hall import GOLD, INK, RED, STONE, WOOD, dais, empress
from s06_trace import kernel, render

S = shot("S06")
JET, = S["pyro"]
SEAT = (0, 32.2, .54)
STEPS = (28.16, 28.64, 29.15)
LAMPS = np.array([(x, y, 3.22 + .24 * np.sin(y + x)) for y in np.arange(2, 34, 4) for x in (-3., -1., 1., 3.)])
DANCERS = [(-.62, 3.4), (.98, 4.6), (-.68, 6.6), (1.25, 7.2), (.45, 8.8), (-1.2, 9.4), (.86, 11.2), (-1.05, 11.65), (1.45, 12.1)]
GUARDS = [(x, y) for y in range(15, 27, 2) for x in (-.85, .85)]



@lru_cache(1)
def hall():
    sys.path.insert(0, str(HERE.parents[1] / "styles" / "realistic" / "blender"))
    from realkit import geo
    g = geo.Geo()
    bays(g)
    g.merge(dais(), geo.xform(t=SEAT))
    for panel in empress(0., .075):
        # Fan the convex parts; the trailing cuffs follow their sewn seams.
        if len(panel) == 76:
            g.add(panel + SEAT, quads=[(i, i+1, 74-i, 75-i) for i in range(37)], mat=INK)
        else:
            g.add(panel + SEAT, [(0, i, i+1) for i in range(1, len(panel)-1)], mat=INK)
    g.add(*geo.box(17, 51, .1, center=(0, 15, -.05)), mat=STONE)
    g.add(*geo.box(17, 51, .1, center=(0, 15, 7.45)), mat=WOOD)
    for j, y in enumerate(STEPS):
        g.add(*geo.box(7, 9, .18, center=(0, y + 4.5, .09 + .18 * j), bevel=.012), mat=STONE)
        g.add(*geo.box(6.96, .022, .012, center=(0, y, .163 + .18*j)), mat=GOLD)
    for j in range(8):
        y = 1 + j * 4.1
        g.add(*geo.box(11, .4, .54, center=(0, y, 5.65)), mat=WOOD)
        for side in (-1, 1):
            x = 3.55 * side
            at = y + side * 1.05
            g.add(*geo.tube([(x, at, 0), (x, at, 7.4)], .35, 64), mat=RED)
            for z, r, width, mat in [(.08, .49, .16, STONE), (.19, .42, .07, GOLD), (.28, .39, .12, WOOD), (.385, .365, .018, GOLD), (5.38, .4, .08, GOLD)]:
                g.add(*geo.tube([(x, at, z-width/2), (x, at, z+width/2)], r, 48), mat=mat)
    g.add(*geo.box(3.8, 2.6, .08, center=(0, 12.9, .74)), mat=WOOD)
    for x in (-1.78, 1.78):
        for y in (11.72, 14.1):
            g.add(*geo.box(.115, .115, .7, center=(x, y, .35)), mat=WOOD)
    for p in LAMPS:
        x, y, z = p
        g.add(*geo.tube([(x, y, z+.28), (x, y, 7.45)], .009, 6), mat=WOOD)
        levels = np.linspace(-1.32, 1.32, 21)
        g.add(*geo.tube([p + [0, 0, .355*np.sin(a)] for a in levels], .276*np.cos(levels)**.71, 80), mat=6)
        for s in (-1, 1):
            g.add(*geo.tube([p + [0, 0, s*.33], p + [0, 0, s*.372]], .133, 24), mat=GOLD)
        g.add(*geo.tube([p + [0, 0, -.35], p + [0, 0, -.65]], [.012, .034], 9), mat=RED)
    return g


@lru_cache(1)
def cast():
    figures = people.figures(["guard", dict(people.RECIPES["lady"], arms="wide")])
    out = []
    for mesh in figures:
        v = np.empty((len(mesh.vertices), 3), np.float32)
        mesh.vertices.foreach_get("co", v.ravel())
        f = np.empty((len(mesh.polygons), 3), np.int32)
        mesh.polygons.foreach_get("vertices", f.ravel())
        # Cluster tiny hair and face triangles, preserving folds and the outline of the hat.
        _, first, index = np.unique(np.round(v / .009), axis=0, return_index=True, return_inverse=True)
        f = index[f]
        f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
        out.append((v[first], f))
    return out


@lru_cache(1)
def uniform():
    """Replace the exposed ankles before posing, so the heel always moves with the boot."""
    from realkit import geo
    v, f = cast()[0]
    f = f[v[f, 2].max(1) > .245]
    g = geo.Geo().add(v, f, mat=np.where(v[f, 2].mean(1)>1.28, INK, 8))
    a = np.arange(32)*np.pi/16
    for side in (-1, 1):
        # Profile from sole through instep and turned cuff to the gathered trousers.
        z, width, length, shift = np.array([
            [0, .056, .128, .048], [.021, .059, .132, .048], [.026, .055, .127, .047],
            [.05, .054, .121, .043], [.068, .049, .079, .004], [.096, .043, .056, -.018],
            [.13, .04, .05, -.017], [.164, .047, .055, -.014], [.168, .051, .058, -.014],
            [.18, .051, .058, -.014], [.184, .044, .053, -.014], [.195, .066, .073, -.012],
            [.212, .073, .078, -.011], [.229, .067, .071, -.01], [.25, .076, .084, -.008], [.36, .08, .086, 0]
        ]).T[..., None]
        crease = 1+.075*(z>.18)*np.cos(8*a+45*z)
        x = side*(.115+width*crease*np.cos(a)+.17*np.maximum(0, shift+length*np.sin(a)))
        y = shift+length*crease*np.sin(a)
        g.add(np.stack((x, y, z+0*a), -1), quads=geo.grid_quads(len(z), len(a)), mat=np.repeat([12]*8+[0, 12]+[13]*5, len(a)))
        g.add(np.stack((x[0], y[0], 0*a), -1), [(0, j, j+1) for j in range(1, len(a)-1)], mat=12)
    v, f, q, fm, qm, _ = g.arrays()
    return v, np.vstack((f, q[:, :3], q[:, [0, 2, 3]])), np.r_[fm, qm, qm]


def actors(g, t, cam):
    from realkit import geo
    _, lady = cast()
    guard_v, guard_f, uniform_mat = uniform()
    for k, (x, y) in enumerate(DANCERS + GUARDS):
        if y < cam.pos[1] - 1.3:
            continue
        dance = k < len(DANCERS)
        v, f = lady if dance else (guard_v, guard_f)
        side = np.sign(x)
        u = np.clip((cam.pos[1] + 3.2 - y) / 3.55, 0, 1)
        jump = np.sin(np.pi*u)
        yaw = side * np.pi / 2 + (np.sin(3*t+k) if dance else .17*side) * (.45 + u)
        # Compress before the push, then flex the trailing ankle and let the hem lag behind.
        v = v.copy()
        v[:, 2] *= 1 - .065*np.sin(2*np.pi*u)
        ankle = np.clip(1 - v[:, 2]/.37, 0, 1)
        v[:, 1] -= jump * ankle**2 * np.where(v[:, 0] > 0, .125, .026)
        v[:, 2] += jump * ankle**2 * np.where(v[:, 0] > 0, .08, .013)
        if dance:
            hem = np.clip(1 - v[:, 2], 0, 1)**2
            v[:, :2] *= 1 + .36*jump*hem[:, None]
            v[:, 1] += .093*jump*hem
        q = v @ geo.rot((0, 0, 1), yaw).T
        q[:, 0] += side * .09 * jump * v[:, 2]
        q += [x + side * (.42 if dance else .31)*u, y, (.12 if dance else .16)*jump]
        mat = np.where(v[f, 2].mean(1) > 1.28, INK, 7) if dance else uniform_mat
        g.add(q, f, mat=mat)
    p = spark_at(S, t)["pos"]
    direction = 2 * np.pi * t * JET["spin"]
    d = np.array([np.cos(direction), np.sin(direction), 0])
    g.add(*geo.tube([p - .168*d, p - .008*d], .035, 36), mat=10)
    for a in (.024, .033, .134, .146):
        g.add(*geo.tube([p - a*d, p - (a+.005)*d], .036, 36), mat=GOLD)
    banquet(g, t)


def prepare(size, quality):
    kernel()
    hall()
    cast()


def smoke(t):
    # The camera overtakes the smoke. Fade it just before the lens goes through.
    i = np.arange(int((t-JET["t"])*100)-22, int((t-JET["t"])*100))
    born = JET["t"] + i/100
    age = t - born
    pos = np.stack([path_at(S["spark"], q) for q in born])
    pos[:, 0] += .074*np.cos(1.61*i)
    pos[:, 2] += age*.64
    return Puffs(pos, .05+.9*age, .13*np.clip(1-age/.175, 0, 1), i+371)


def frame(t, size, quality):
    prepare(size, quality)
    from realkit import geo
    cam = camera_at(S, t)
    rat = spark_at(S, t)["pos"]
    lamps = [Light(p, np.array([5.4, 1.55, .42])*.45, .52) for p in sorted(LAMPS, key=lambda p: abs(p[1] - cam.pos[1]))[:8]]
    angle = 2*np.pi*t*JET["spin"]
    tip = rat + [.028*np.cos(angle), .028*np.sin(angle), .041]
    fire = Light(tip, np.array([.62, .27, .062])*28*(1+.064*np.cos(angle)), .03)
    g = geo.Geo().merge(hall())
    actors(g, t, cam)
    view, wet = render(g, size, cam, {"look": 4, "draft": 8, "final": 16}[quality], [fire, *lamps])
    sparks = Segments.join([pyro.segments(S["pyro"], t, .005), filings(JET, t, cam.pos, .005)])
    depth = cam.view(sparks.a)[:, 2]
    sparks.rgb *= (.83*np.clip((depth-.27)/.52, 0, 1)**1.35)[:, None]
    height = np.searchsorted(STEPS, sparks.a[:, 1]) * .18
    for p in (sparks.a, sparks.b):
        p[:, 2] = np.maximum(p[:, 2], height + .002)
    sparks.rgb *= np.where(sparks.a[:, 2:] <= height[:, None]+.003, .24, 1)
    sparks.one = np.ones(len(sparks.r), np.uint8)
    move = tuple(camera_at(S, t + dt) for dt in (-1/500, 1/500))
    mirror = Segments(*(p * [1, 1, -1] + np.column_stack((0*height, 0*height, 2*height)) for p in (sparks.a, sparks.b)), sparks.rgb, sparks.r, sparks.one)
    reflected = np.zeros_like(view.hdr)
    look.sparks(reflected, np.full_like(view.z, np.inf), cam, sweep(mirror, cam, *move, size), lens=lens_at(S, t))
    view.hdr += cv2.GaussianBlur(reflected, (0, 0), .85, sigmaY=size[1]/220) * wet[..., None]
    # Shorter exposure for the hot grit. At ground level dust sweeps through the field faster than the columns.
    grains = sweep(sparks, cam, *move, size)
    motion = tuple(camera_at(S, t + dt) for dt in (-1/120, 1/120))
    # The table blocks the soft pools. Light reflected from the red cloth reaches its underside.
    view.hdr *= .9 + .42*np.exp(-((cam.pos[1]-12.85)/1.34)**2)
    # The last pool of lantern light ends at the foot of the stairs.
    view.hdr *= 1 - .59*np.clip((cam.pos[1]-25.95)/2.22, 0, 1)
    view.hdr *= 1 - .94*np.clip((cam.pos[1]-29.2)/.9, 0, 1)**2
    view.hdr = smear(view.hdr, view.z, cam, *motion)
    # The burning paper lip further lights the smoke but stays smaller than the tube itself.
    # As the nozzle turns away the body hides the lip. Hot flakes spill over the top of the paper.
    lip = rat + [0, 0, .029]
    core = Segments(np.stack((rat, lip)), np.stack((rat, lip)), np.array([[.012, .007, .0028], [.0022, .00125, .00042]]), np.array([.009, .004]))
    # The paper shields the smoke from most of the direct light.
    scatter = Light(fire.pos, fire.rgb*.31, fire.size)
    return world.finish(S, t, cam, view, Segments.join([grains, core]), [scatter], own_spark=True, puffs=smoke(t))
