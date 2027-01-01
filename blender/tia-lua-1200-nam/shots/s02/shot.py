"""Slow motion above the mortar. All distances in the combustion model are millimetres."""

import cv2
import numpy as np
from s02_bed import K, MM, S, SCALE, camera, grains, lamps, plates

from kits.world.paint import smoke_over
from film import Light, Puffs, Frame, Segments, camera_at, lens_at, spark_at
from kits import ember, world
from kits.look import api as look
from kits.pyro import api as pyro
from kits.pyro.palette import black_body


def prepare(size, quality):
    plates(size, quality)


def front(t):
    f = S["front"]
    return 1000 * f["radius"] * max(0, (t - f["t"]) / f["seconds"]) ** 1.5


def distance(x, y):
    return np.hypot(x, y - K["pos"][1] * 1000) + 0.34 * np.sin(4 * x + y) * np.cos(3 * y) + 0.13 * np.cos(9 * x - 7 * y)


def bed(t, size, quality, radius):
    sources = lamps()
    for i, lamp in enumerate(sources):
        lamp.rgb = black_body(2100 if not i else 2450) * MM**2 * (8 if not i else 9 * min(1, radius / 4))
    a, b = plates(size, quality)
    view = world.slide(a, b, sources, camera(t), S["look"])
    z = view.z / SCALE
    rgb = view.hdr
    # Close rare disocclusions between the two fields of view.
    gaps = ~np.isfinite(z)
    if gaps.any():
        rgb[gaps] = cv2.dilate(rgb, np.ones((5, 5), np.uint8))[gaps]
        z[gaps] = cv2.erode(z, np.ones((5, 5), np.uint8))[gaps]
        np.minimum(z, 0.1, out=z)
    return rgb, z


def burn(rgb, z, cam, R):
    h, w = z.shape
    v, u = np.indices(z.shape, dtype=np.float32)
    f = cam.focal(h)
    x = (u + 0.5 - w / 2) / f * z * 1000
    y = (cam.pos[1] + z * (cam.forward[1] + cam.up[1] * (h / 2 - v - 0.5) / f)) * 1000
    x, y = x.astype(np.float32), y.astype(np.float32)
    behind = R - distance(x, y)
    # The edges facing the flame go first. Keep the shadowed facets dark within the ring.
    fuel = np.clip(rgb[:, :, 0] * 7, 0, 1)
    grain = np.random.default_rng(8).normal(size=(512, 512)).astype(np.float32)
    fissure = cv2.remap(grain, x * 7 + 256, y * 7 + 256, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    fissure += 0.47 * cv2.remap(grain, x * 26 + 256, y * 26 + 256, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    # Pitted, uneven crystal faces. The same inclusions turn luminous when
    # the front arrives. Keep this noise fixed to the bed as the camera sinks.
    pores = cv2.remap(grain, x * 61 + 256, y * 61 + 256, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    rgb *= np.exp(0.46 * fissure + 0.37 * pores - 0.13)[..., None]
    hot = np.exp(-np.maximum(behind, 0) / 0.35 - np.maximum(-behind, 0) * 8)
    fire = (fuel**1.2 + 0.008) * hot * min(1, R * 2) * np.exp(fissure * 0.94)
    # The front ignites the skin first. Heat soaks into deeper grains behind it
    # and their fissures continue to radiate until the cut.
    soaked = 1 - np.exp(-np.maximum(behind, 0) * 1.8)
    heat = (R / (1000 * S["front"]["radius"])) ** 3
    clinker = np.exp(fissure * 1.45 + pores * 0.32 - 0.65)
    glow = soaked * (0.15 + 0.85 * heat) * (0.095 + 3.4 * fuel) * clinker
    rgb[:, :, 0] += glow * 2.4
    rgb[:, :, 1] += glow * (0.16 + 0.68 * heat)
    rgb[:, :, 2] += glow * (0.018 + 0.16 * heat)
    rgb[:, :, 0] += fire * 16
    rgb[:, :, 1] += fire**1.55 * 6
    rgb[:, :, 2] += fire**2 * 1.85


def flying(t):
    # Ejections start on individual crystals. A tumbling shard presents a changing
    # cross section and leaves a narrower, cooling streak over the shutter.
    p, r, kind = grains()
    rng = np.random.default_rng(338)
    n = len(r)
    delay = np.maximum(0, distance(*p[:, :2].T) - 0.45)
    f = S["front"]
    age = t - f["t"] - f["seconds"] * (delay / (f["radius"] * 1000)) ** (2 / 3)
    life = rng.uniform(0.09, 0.31, n)
    v = rng.normal([0, -6, 29], [14, 12, 10], p.shape)
    g = np.array([0, 0, 98])

    def where(a):
        u = np.maximum(0, a[:, None])
        return (p + u * (v - u * g)) * 0.001

    keep = (age > 0) & (age < life) & (rng.random(n) < 0.34)
    u = np.clip(age / life, 0, 1)
    start = where(age)
    end = where(age - 1 / 60)
    width = r * 2e-5
    power = rng.uniform(0.1, 1, n) * 2e-7 * (1 - u) ** 2
    tint = black_body(3100 - 1850 * u)
    # The bright head dies into a narrow red tail.
    trail = []
    for i in range(5):
        a = start + (end - start) * (i / 5)
        b = start + (end - start) * ((i + 1) / 5)
        flux = (0.7**i) * 0.27 * power[:, None] * black_body(3100 - 1850 * u - 90 * i)
        trail.append(Segments(a[keep], b[keep], flux[keep], width[keep] * (1 - 0.11 * i)))
    sparks = Segments.join(trail)
    spin = age * 31 + np.arange(n)
    offset = np.stack((np.cos(spin), np.sin(spin), np.sin(2 * spin)), 1) * r[:, None] * 0.00031
    leaping = keep & (kind > 0)
    shard = 0.4 * offset[leaping]
    head = start[leaping]
    shards = Segments(head - shard, head + shard, (tint * power[:, None] * 0.23)[leaping], 3 * width[leaping])
    # Shortening crystalline tips gather into rounded beads just ahead of ignition.
    melt = (kind == 2) & (age < 0) & (age > -0.1)
    a = 1 + age[melt] * 10
    at = p[melt] * 0.001
    at[:, 2] += r[melt] * 0.00072
    tip = offset[melt] * (1 - a[:, None])
    beads = Segments(at - tip, at + tip, (a**2)[:, None] * [2e-7, 1.5e-7, 8e-8], r[melt] * 0.00045 * (0.2 + a))
    return Segments.join([sparks, shards, beads])


def jets(t, R):
    points, r, kind = grains()
    rng = np.random.default_rng(178)
    delay = distance(*points[:, :2].T) - rng.uniform(0, 0.5, len(points))
    active = (delay < R) & (delay > R - 1.45) & (kind > 0) & (points[:, 2] > -0.17)
    cues = []
    for i in np.flatnonzero(active):
        p = points[i] + [0, 0, r[i] * 0.65]
        heat = np.sin(np.pi * (R - delay[i]) / 1.45)
        cues.append(
            dict(
                kind="flame",
                pos=p * 0.001,
                width=r[i] * 0.00115,
                height=(0.0006 + 0.005 * r[i]) * heat * (0.79 + 0.32 * np.sin(i * 72 + t * 16)),
                t=S["front"]["t"],
                t1=S["t1"],
                whole=True,
                life=0.19,
                rate=210,
                power=heat**2 * 7e-7,
                colour="blue" if kind[i] == 1 else "violet",
                seed=int(i) + 21,
            )
        )
    gas = pyro.segments(cues, t)
    # Bend each tongue along a smooth eddy. Sample the curve inside long
    # streaks so the thin tips turn without breaking into angular zigzags.
    def bend(point):
        x, y, z = point.T * 1000
        point[:, 0] += 0.000056 * z * np.sin(5 * z + 3 * x - 14 * t + np.sin(5 * y))
        return point

    knots = [bend(gas.a + (gas.b - gas.a) * u) for u in np.linspace(0, 1, 4)]
    return Segments.join([Segments(a, b, gas.rgb / 3, gas.r) for a, b in zip(knots, knots[1:])])


def smoke(rgb, z, cam, t, R):
    p, r, kind = grains()
    source = (kind > 0) & (np.arange(len(r)) % 3 == 0)
    p = p[source]
    delta = R - distance(*p[:, :2].T)
    lit = (delta > 0) & (delta < 5)
    rise = delta[lit]
    loc = p[lit] + np.stack((0.24 * np.sin(3 * rise + t), -0.22 * rise, 0.95 + 0.58 * rise), 1)
    puffs = Puffs(loc * 0.001, (0.62 + 0.34 * rise) * 0.001, 0.065 * np.sin(np.pi * rise / 5), np.flatnonzero(lit))
    a = np.arange(12) * np.pi / 6
    points = np.stack((R * np.sin(a), R * np.cos(a), np.ones_like(a)), 1)
    lamps = [Light(q * 0.001, np.array([1, 0.33, 0.1]) * min(1, R / 4) * 0.00009, 0.0016) for q in points]
    smoke_over(rgb, z, cam, puffs, lamps, S["look"])


def frame(t, size, quality):
    cam, R = camera_at(S, t), front(t)
    rgb, z = bed(t, size, quality, R)
    burn(rgb, z, cam, R)
    k = spark_at(S, min(t, S["spark"][-1]["t"]))
    remnant = np.exp(-max(0, R - 1) * 0.7)
    # The fissures still shine at one percent radiance. Close them gradually
    # as the last fragments leave the core, before the four white frames.
    cooled = np.clip((R - 6.8) / 2.6, 0, 1)
    remnant *= 1 - cooled**2 * (3 - 2 * cooled)
    if remnant > 0:
        core = rgb.copy()
        depth = z.copy()
        ember.draw(core, depth, cam, k["pos"], k["r"], t, k["kelvin"], k["tint"], k["power"])
        rgb += (core - rgb) * remnant
        z = np.where(depth < z, depth * remnant + np.minimum(z, 0.1) * (1 - remnant), z)
    lens = (cam.view(K["pos"])[2] + 0.00015, lens_at(S, t)[1] * 0.21)
    if R > 0:
        smoke(rgb, z, cam, t, R)

        # The common ballistics run at Earth gravity. Tenfold slow motion here
        # needs ten times the launch speed and drag in physical seconds.
        cue = S["pyro"][0]
        clock = 10
        real = dict(
            cue,
            speed=cue["speed"] * clock,
            drag=cue["drag"] * clock,
            life=cue["life"] / clock,
            rate=cue["rate"] * clock,
            t1=cue["t"] + (cue["t1"] - cue["t"]) / clock,
        )
        spray = pyro.segments([real], cue["t"] + (t - cue["t"]) / clock, shutter=1 / (60 * clock))
        spray.rgb *= 0.33
        spray.r *= 0.32
        seg = Segments.join([jets(t, R), flying(t), spray])
        look.sparks(rgb, z, cam, seg, lens=lens)
    return Frame(look.defocus(rgb, z, cam, lens).clip(0), z)
