"""Slow motion above the mortar. All distances in the combustion model are millimetres."""

import cv2
import numpy as np
from s02_fracture import break_up, cinders
from s02_bed import K, MM, S, SCALE, camera, grains, lamps, plates

from kits.world.paint import smoke_over
from film import Light, Puffs, Frame, Segments, camera_at, lens_at, spark_at
from kits import ember, world
from kits.look import api as look
from kits.pyro import api as pyro
from kits.pyro.palette import black_body, colour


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
    # Match the pool of warm light in the mortar. As the first grains catch,
    # their own radiation takes over from the coal without lighting the corners.
    contact = max(0, 1 - radius / 2)**2
    sources[0].rgb *= 1 + 3.9 * contact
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


def burn(rgb, z, cam, R, light):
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
    # Shear only the texture coordinates. The front and spill travel along the bed.
    up = (cam.pos[2] + z * (cam.forward[2] + cam.up[2] * (h / 2 - v - 0.5) / f)) * 1000
    tx, ty = x + 0.83 * up.astype(np.float32), y + 0.57 * up.astype(np.float32)
    fissure = cv2.remap(grain, tx * 7 + 256, ty * 7 + 256, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    fissure += 0.47 * cv2.remap(grain, tx * 26 + 256, ty * 26 + 256, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    # Pitted, uneven crystal faces. The same inclusions turn luminous when
    # the front arrives. Keep this noise fixed to the bed as the camera sinks.
    pores = cv2.remap(grain, tx * 61 + 256, ty * 61 + 256, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    rgb *= np.exp(0.46 * fissure + 0.37 * pores - 0.13)[..., None]
    if R > 0:
        spill = cv2.remap(light, x * 16 + 256, y * 16 + 256, cv2.INTER_LINEAR)
        rgb += spill * ((0.035 + fuel) * np.exp(0.5 * fissure))[..., None]
    hot = np.exp(-np.maximum(behind, 0) / 0.35 - np.maximum(-behind, 0) * 8)
    fire = (fuel**1.2 + 0.008) * hot * min(1, R * 2) * np.exp(fissure * 0.94)
    # The front ignites the skin first. Heat soaks into deeper grains behind it
    # and their fissures continue to radiate until the cut.
    soaked = 1 - np.exp(-np.maximum(behind, 0) * 1.8)
    heat = (R / (1000 * S["front"]["radius"])) ** 3
    clinker = np.exp(fissure * 1.45 + pores * 0.32 - 0.65)
    glow = soaked * (0.15 + 0.85 * heat) * (0.095 + 3.4 * fuel) * clinker
    # The temperature belongs to the grain, even behind the advancing front.
    q = glow / (glow + 1.1)
    kelvin = 1050 + 1900 * q
    rgb += black_body(kelvin) * (glow * (0.55 + 5.5 * q**2) * 1.6)[..., None]
    rgb[:, :, 0] += fire * 16
    rgb[:, :, 1] += fire**1.55 * 6
    rgb[:, :, 2] += fire**2 * 1.85


def trails(cam, size, seg):
    # Integrate a continuous cooling trail at subpixel spacing. Short capsules
    # leave regularly spaced bright joints on the long, near-camera paths.
    x, y, _ = cam.project(seg.a, size)
    u, v, _ = cam.project(seg.b, size)
    n = np.clip(np.ceil(np.hypot(x-u, y-v) * 1.25), 4, 480).astype(int)
    i = np.repeat(np.arange(len(n)), n)
    q = (np.arange(n.sum()) - np.repeat(np.cumsum(n)-n, n) + 0.5) / n[i]
    point = seg.a[i] + (seg.b[i] - seg.a[i]) * q[:, None]
    white = np.exp(-q * 32)
    tint = black_body(1100 + 2000 * (1 - q)**3 + 3700 * white)
    power = seg.rgb[i, 0] / n[i] * (1-q)**2 * (1 + 9 * white)
    return Segments(point, point, tint * power[:, None], seg.r[i] * (1.0 - 0.85*q))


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
    # A few shards from the near lip cross the pupil. Keep their direction
    # fixed in the bed, so the descending lens meets them on different paths.
    near = (np.arange(n) % 11 == 2) & (np.abs(p[:, 0]) < 6)
    v[near] = rng.normal([0, -41, 61], [12, 8, 10], (near.sum(), 3))
    life[near] = 0.29
    g = np.array([0, 0, 98])

    def where(a):
        u = np.maximum(0, a[:, None])
        return (p + u * (v - u * g)) * 0.001

    keep = (age > 0) & (age < life) & (rng.random(n) < 0.34)
    u = np.clip(age / life, 0, 1)
    start = where(age)
    end = where(age - rng.uniform(0.006, 0.038, n))
    spin = age * 31 + np.arange(n)
    width = r * (1.7e-5 + 1.2e-5 * np.sin(spin)**2)
    power = rng.uniform(0.15, 1, n) * 1.5e-7 * (1 - u)**1.6
    sparks = Segments(start[keep], end[keep], power[keep, None] * colour("white"), width[keep])
    offset = np.stack((np.cos(spin), np.sin(spin), np.sin(2 * spin)), 1) * r[:, None] * 0.00031
    # Shortening crystalline tips gather into rounded beads just ahead of ignition.
    melt = (kind == 2) & (age < 0) & (age > -0.1)
    a = 1 + age[melt] * 10
    at = p[melt] * 0.001
    at[:, 2] += r[melt] * 0.00072
    tip = offset[melt] * (1 - a[:, None])
    beads = Segments(at - tip, at + tip, (a**2)[:, None] * [2e-7, 1.5e-7, 8e-8], r[melt] * 0.00045 * (0.2 + a))
    return sparks, beads


def jets(t, R):
    points, r, kind = grains()
    rng = np.random.default_rng(178)
    delay = distance(*points[:, :2].T) - rng.uniform(0, 0.5, len(points))
    active = (delay < R) & (kind > 0) & (points[:, 2] > -0.17)
    parts = []
    # Irradiance on the mortar in bed coordinates, sampled on the actual
    # facets in burn(). Each grain lights a patch about two neighbours across.
    light = np.zeros((512, 512, 3), np.float32)
    for i in np.flatnonzero(active):
        p = points[i] + [0, 0, r[i] * 0.65]
        # Leave low, uneven tongues over the salts as the front moves on.
        age = R - delay[i]
        pulse = 0.36 + 0.14 * np.sin(i * 23 + t * 15)
        heat = max(np.sin(np.pi * min(age / 1.45, 1)), pulse * min(1, age))
        salt = "blue" if kind[i] == 1 else "violet"
        x, y = np.rint(p[:2] * 16 + 256).astype(int)
        v, u = np.ogrid[-30:31, -30:31]
        spill = np.maximum(0, 1 / (1 + (u*u + v*v) / 64) - 0.07)
        light[y-30:y+31, x-30:x+31] += spill[..., None] * colour(salt) * heat**2 * 0.68

        h = (0.0006 + 0.005 * r[i]) * heat * (0.79 + 0.32 * np.sin(i * 72 + t * 16))
        root = p * 0.001
        # Thin sheets of vapour curl together, then fray as they rise.
        strands = np.random.default_rng(i + 21)
        n = 19
        phase = strands.uniform(-1, 1, (n, 1))
        wind = 13*t + i*71 + phase
        q = np.linspace(0, 1, 16)[None, :]
        height = h * (0.82 + 0.19 * np.sin(wind) + 0.14 * phase)
        width = r[i] * 0.00052
        side = strands.normal(size=(n, 2)) * width
        bend = wind - 1.1*q - 4.6*q**2
        x = side[:, :1] * (1-0.68*q) + height * q**1.4 * 0.16 * np.sin(bend)
        y = side[:, 1:] * (1-0.68*q) + height * q**1.3 * 0.09 * np.cos(bend)
        path = root + np.stack((x, y, height*q), axis=-1)
        mid = (q[:, 1:] + q[:, :-1]) / 2
        taper = (1-mid)**2 * (0.72 + 0.28*np.cos(wind - 6*mid))
        tint = colour(salt) + np.exp(-10*mid.T) * [0.31, 0.27, 0.22]
        power = (heat**2 * 5e-7 / taper.size) * taper[..., None] * tint
        radii = width * (0.04 + 0.18 * taper)
        parts.append(Segments(path[:, :-1].reshape(-1, 3), path[:, 1:].reshape(-1, 3), power.reshape(-1, 3), radii.ravel()))
        halo = (colour(salt) + [0.5, 0.36, 0.14]) * heat**2 * 1.2e-7
        parts.append(Segments(root[None], root[None], halo[None], np.array([width * 1.6])))
    return Segments.join(parts), light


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


def coal(rgb, z, cam, t, R):
    k = spark_at(S, min(t, S["spark"][-1]["t"]))
    if t < 11.76:
        power = k["power"] / (1 + 2.5 * min(R, 3) / 3)
        ember.draw(rgb, z, cam, k["pos"], k["r"], t, k["kelvin"], k["tint"], power)
    elif t < 12.05:
        break_up(rgb, z, cam, k, t)


def incandescent(rgb, R):
    # The hot cores approach white before their scattered light can wash out
    # the cool crust. Work on resolved light so out-of-focus grains stay soft.
    if R <= 3:
        return
    red = rgb[..., :1]
    crust = red**2 / (red**2 + 0.27**2)
    core = red**2 / (red**2 + 4.8**2)
    white = red * np.array([1, 0.95, 0.84], np.float32)
    developed = (rgb + core * (white - rgb)) * (crust / (1 + red/9))
    rgb += min(1, (R - 3) / 4.5) * (developed - rgb)


def frame(t, size, quality):
    cam, R = camera_at(S, t), front(t)
    rgb, z = bed(t, size, quality, R)
    gas, light = jets(t, R)
    burn(rgb, z, cam, R, light)
    coal(rgb, z, cam, t, R)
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
        spray.rgb *= 0.34
        spray.r *= 0.135
        fragments, beads = flying(t)
        look.sparks(rgb, z, cam, beads, lens=lens)
    rgb = look.defocus(rgb, z, cam, lens).clip(0)
    incandescent(rgb, R)
    look.sparks(rgb, z, cam, gas, lens=lens)
    if R > 0:
        streaks = trails(cam, size, Segments.join([fragments, spray]))
        look.sparks(rgb, z, cam, streaks, lens=lens)
        look.sparks(rgb, z, cam, cinders(t, K["pos"]), lens=lens)
    return Frame(rgb, z)
