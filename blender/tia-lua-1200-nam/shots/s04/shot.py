"""Mulberry paper, written in soot ink and opened from behind by fire."""
from functools import lru_cache

import cv2
import numba as nb
import numpy as np

from film import HERE, Frame, Segments, camera_at, shot, spark_at
from kits import world
from kits.look import api as look
from kits.pyro import grains
from kits.pyro.palette import black_body
from previs.past import PLACE, STROKES, _next_picture

S = shot("S04")
BURN = S["burn"]
HANDOFF = shot("S05")
COAL = black_body(np.array(1950.0))


def writing():
    # Each span indexes the first and last spark keys belonging to a stroke.
    spans = [(1, 2), (3, 4), (5, 6), (7, 8), *[(i, i + 1) for i in range(9, 47, 2)]]
    keys = S["spark"]
    paths = []
    for (first, last), (char, stroke) in zip(spans, [(c, p) for c in "火藥" for p in STROKES[c]], strict=True):
        x, z, scale = PLACE[char]
        p = np.asarray(stroke) * scale + [x, z]
        length = np.r_[0., np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        paths.append((p, length / length[-1], keys[first]["t"], keys[last]["t"], char))
    return paths


PATHS = writing()


@lru_cache(3)
def alley(size):
    if not (HANDOFF_DIR / "shot.py").exists():
        return _next_picture(size)
    from run import PRESETS, real

    quality = next(q for q, (dimensions, _) in PRESETS.items() if dimensions == size)
    return real("S05").frame(HANDOFF["t0"], size, quality).hdr


# S05 is another card and may land after this one.

HANDOFF_DIR = HERE / "shots" / "s05"


@nb.njit(cache=True, inline="always")
def smooth(a, b, x):
    u = min(1., max(0., (x - a) / (b - a)))
    return u * u * (3. - 2. * u)


@nb.njit(cache=True, inline="always")
def hash_cell(x, y, seed):
    n = (x * 73856093) ^ (y * 19349663) ^ (seed * 83492791)
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return (n ^ (n >> 16)) / 4294967295.


@nb.njit(cache=True, inline="always")
def noise(x, y, seed):
    i, j = int(np.floor(x)), int(np.floor(y))
    u, v = smooth(0., 1., x - i), smooth(0., 1., y - j)
    a = hash_cell(i, j, seed) * (1 - u) + hash_cell(i + 1, j, seed) * u
    b = hash_cell(i, j + 1, seed) * (1 - u) + hash_cell(i + 1, j + 1, seed) * u
    return a * (1 - v) + b * v


@nb.njit(cache=True)
def stamp(field, p, q, r0, r1, reach, x0, z0, step):
    """Signed distance to a tapered brush stroke, evaluated only near the stroke."""
    h, w = field.shape
    a, b = q - p
    norm = max(a * a + b * b, 1e-12)
    margin = reach + max(r0, r1)
    left = max(0, int(np.floor((min(p[0], q[0]) - margin - x0) / step)))
    right = min(w, 1 + int(np.ceil((max(p[0], q[0]) + margin - x0) / step)))
    top = max(0, int(np.floor((z0 - max(p[1], q[1]) - margin) / step)))
    bottom = min(h, 1 + int(np.ceil((z0 - min(p[1], q[1]) + margin) / step)))
    for i in range(top, bottom):
        for j in range(left, right):
            dx, dz = x0 + j * step - p[0], z0 - i * step - p[1]
            u = min(1., max(0., (dx * a + dz * b) / norm))
            d = np.sqrt((dx - a * u) ** 2 + (dz - b * u) ** 2) - r0 - (r1 - r0) * u
            field[i, j] = min(field[i, j], d)


def ink_fields(t, shape, x0, z0, step, heat_start):
    dry = np.full(shape, .25, np.float32)
    heat = dry.copy()
    stroke = dry.copy()
    tip = None
    count = len(PATHS)
    for i, (points, keys, start, end, char) in enumerate(PATHS):
        if t < start:
            break
        progress = min(1., (t - start) / (end - start))
        reach = .015
        stroke.fill(.25)
        for k, (p, q) in enumerate(zip(points, points[1:])):
            if progress < keys[k]:
                break
            u0, u1 = keys[k], min(progress, keys[k + 1])
            tip = p + (q - p) * ((u1 - u0) / (keys[k + 1] - u0))
            width = .017 if char == "火" else .0125
            r0, r1 = width * (1.24 - .79 * np.array([u0, u1]) ** 1.5)
            stamp(stroke, p, tip, r0, r1, reach, x0, z0, step)
        np.minimum(dry, stroke, out=dry)
        wait = heat_start + .32 * i / (count - 1)
        if t >= wait:
            np.minimum(heat, np.maximum(-.004, stroke) + .005 * smooth(.12, .38, t - wait), out=heat)
    return dry, heat, tip


FIBRE_SCALE = 1620


@lru_cache(1)
def pulp_fibres():
    """Overlapping kozo strands in two loose lays, each with an off-axis shadow."""
    rng = np.random.default_rng(704)
    h, w = 1830, 2670
    height = np.zeros((h, w), np.uint8)
    yy, xx = rng.uniform(0, h, 31000), rng.uniform(0, w, 31000)
    for x, y in zip(xx, yy):
        length = rng.lognormal(2.65, .62)
        angle = rng.normal(.47 if rng.random() < .62 else -1.15, .45)
        u = np.linspace(-.5, .5, 5)
        curve = u**2 * rng.uniform(-.48, .48)
        line = np.stack([x + (u * np.cos(angle) - curve * np.sin(angle)) * length,
                         y + (u * np.sin(angle) + curve * np.cos(angle)) * length], -1)
        cv2.polylines(height, [np.rint(line * 16).astype(np.int32)], False, int(rng.uniform(22, 180)), 1, cv2.LINE_AA, shift=4)
    return height


def fibre_light(size, x0, z0, step):
    atlas = pulp_fibres()
    h, w = atlas.shape
    transform = np.array([[step * FIBRE_SCALE, 0, x0 * FIBRE_SCALE + w / 2],
                          [0, step * FIBRE_SCALE, h / 2 - z0 * FIBRE_SCALE]])
    flags = cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
    front = cv2.warpAffine(atlas, transform, size, flags=flags, borderMode=cv2.BORDER_REFLECT).astype(np.float32)
    transform[0, 2] += 1.0
    transform[1, 2] -= .33
    shadow = cv2.warpAffine(atlas, transform, size, flags=flags, borderMode=cv2.BORDER_REFLECT)
    return (front - .67 * shadow) / 255


@nb.njit(cache=True, parallel=True)
def surface(ink, heat, strands, x0, z0, step, lamp, age):
    h, w = ink.shape
    hdr = np.empty((h, w, 3), np.float32)
    for i in nb.prange(h):
        z = z0 - i * step
        for j in range(w):
            x = x0 + j * step
            pulp = noise(x * 66, z * 63, 4)
            long = noise((x + .39 * z) * 850, (z - .23 * x) * 105, 5)
            cross = noise((x - .85 * z) * 745, (z + .74 * x) * 145, 6)
            fibre = .64 * long + .36 * cross
            strand = strands[i, j]
            depth = .69 + .28 * pulp + .11 * fibre + .36 * strand
            ripple = noise(x * 4.3, z * 6., 8)
            fox = noise(x * 28 + 2 * pulp, z * 39, 18) ** 4 * noise(x * 7, z * 8, 7) ** 2
            side = .009 + .19 * np.exp(-((x + .29) / .42) ** 2 - ((z - .01 + .27 * x) / .38) ** 2)
            side *= .37 + .66 * ripple
            side *= 1. - .62 * smooth(.19, .63, x + .29 * z)
            lit = side * depth * (1. - .68 * fox)
            ruling = abs((x + .21 + .0012 * (pulp - .5)) % .42 - .21)
            cinnabar = (1. - smooth(.0005, .0024, ruling)) * (.32 + .58 * fibre)
            bleed = 1. - smooth(-.0007, .0023, ink[i, j] + .0018 * (fibre - .5) - .0045 * strand)
            lacquer = (.006 + .14 * max(0, strand)) * smooth(.39, .94, cross) * (.36 + side * 4)
            glow = np.exp(-((x - lamp[0]) ** 2 + (z - lamp[1]) ** 2) / .0030) * lamp[2]
            temperature = heat[i, j] + strand * .0018
            coal = np.exp(-((temperature + .002) / .0052) ** 2)
            coal *= .11 + 2.9 * smooth(.39, .93, pulp * .44 + fibre * .36 + .20 * ripple)
            coal *= 1 - smooth(.32, .67, age)
            char = .72 * (1 - smooth(.001, .011, temperature)) * smooth(.08, .47, age)
            lit *= 1 - char
            firelight = .050 * np.exp(-max(0., temperature) / .006) * (1 - smooth(.32, .67, age))
            hdr[i, j, 0] = lit * (1 - .23 * cinnabar) * (1 - .986 * bleed) + bleed * lacquer + .73 * glow + coal * 2.8 + firelight
            hdr[i, j, 1] = lit * .67 * (1 - .80 * cinnabar) * (1 - .981 * bleed) + bleed * lacquer * .72 + .29 * glow + coal * .58 + .24 * firelight
            hdr[i, j, 2] = lit * .38 * (1 - .78 * cinnabar) * (1 - .975 * bleed) + bleed * lacquer * .51 + .08 * glow + coal * .087 + .042 * firelight
    return hdr


def brush(hdr, z, cam, tip, size):
    w, h = size
    # The tapered tuft flattens at the nib. The ferrule and hand remain in shadow.
    p = np.array([tip[0], -0.010, tip[1]])
    q = p + [.225, -.280, .704]
    ax, ay, az = cam.project(p, size)
    bx, by, bz = cam.project(q, size)
    yy, xx = np.ogrid[:h, :w]
    dx, dy = bx - ax, by - ay
    radial = np.hypot(dx, dy)
    along = ((xx + .5 - ax) * dx + (yy + .5 - ay) * dy) / radial**2
    across = ((xx + .5 - ax) * -dy + (yy + .5 - ay) * dx) / radial
    radius = h * np.interp(along, [0, .023, .103, .171, .198, .267, 1], [.002, .009, .019, .017, .023, .023, .019])
    width = across / radius
    mask = np.clip((1 - np.abs(width)) * radius + .5, 0, 1)
    mask *= np.clip(along * radial + .5, 0, 1) * np.clip((1 - along) * radial + .5, 0, 1)
    strand = .39 + .61 * np.sin(width * 82 + 14 * along + 2 * np.sin(along * 73)) ** 6
    edge = .07 + .93 * np.exp(-((width + .72) / .35) ** 2)
    glint = (.041 * np.exp(-3.1 * np.maximum(along, 0)) * strand + .018) * edge
    band = (along > .171) & (along < .267)
    glint += band * (.022 + .014 * np.sin(along * 860)) * edge
    hdr *= 1 - mask[..., None]
    hdr += (mask * glint)[..., None] * [.94, .55, .27]
    z[mask > .5] = (az + (bz - az) * along)[mask > .5]
    return p


def spark(hdr, z, cam, pos, radius, power):
    # An incandescent kernel sits inside its own gold skirt, with very little bloom.
    core = Segments(np.array([pos]), np.array([pos]), np.array([[1., .91, .72]]) * power * radius**2, np.array([radius]))
    look.sparks(hdr, z, cam, core)


@lru_cache(1)
def cinder_sources():
    rng = np.random.default_rng(940)
    velocity = rng.normal(0, 6.2, (4, 3))
    velocity[:, 1] = -np.abs(velocity[:, 1]) - 2.5
    velocity[:, 2] += 4.4
    return velocity, rng.uniform(.15, .42, len(velocity)), rng.uniform(.004, .011, len(velocity))


def cinders(hdr, z, cam, t):
    velocity, life, power = cinder_sources()
    count = len(velocity)
    for k in range(13):
        born = .095 + .065 * k
        age = t - BURN["t"] - born
        if not .02 < age < .57:
            continue
        angle = 2.39996 * k + .4
        u = np.clip((born - .34) / (BURN["t1"] - BURN["t"] - .34), 0, 1)
        radius = .018 + 1.78 * BURN["radius"] * u**2.42
        x, zz = np.asarray(BURN["centre"]) + radius * np.array([np.cos(angle) / .77, np.sin(angle) / 1.12])
        if k < 4:
            x, zz = PATHS[k][0][k % 2]
        scale = 20.
        p = np.array([x, -.011, zz]) * scale
        grains_out = grains.shed(
            p, velocity, 2.2, np.zeros_like(velocity), np.full(count, 1.4), .31, life, power,
            np.array([1., .51, .19]), np.array([1., .22, .035]), np.full(count, .20),
            age, .16, 1 / 60, cam.pos * scale, 800 + k, near=70, most=86, scatter=3.9, grain=.014, metal=.23, short=1.7,
        )
        if not len(grains_out.a):
            continue
        a, b = grains_out.a / scale, grains_out.b / scale
        rgb = grains_out.rgb * .18
        needles = Segments(a, b, rgb, grains_out.r / scale, np.full(len(a), 2, np.uint8))
        heads = Segments(a, a, rgb * [.19, .30, .42], grains_out.r / (scale * 1.2))
        look.sparks(hdr, z, cam, needles, soft=.64)
        look.sparks(hdr, z, cam, heads, soft=.59)


def frame(t, size, quality):
    w, h = size
    cam = camera_at(S, t)
    depth = -cam.pos[1]
    step = depth / cam.focal(h)
    x0, z0 = cam.pos[0] - (w - 1) * step / 2, cam.pos[2] + (h - 1) * step / 2
    age = t - BURN["t"]
    ink, heat, tip = ink_fields(t, (h, w), x0, z0, step, BURN["t"])
    key = spark_at(S, t)
    if tip is None:
        tip = key["pos"][[0, 2]]
    lamp = (*tip, .24 * (1 - smooth(0., .16, age)))
    hdr = surface(ink, heat, fibre_light(size, x0, z0, step), x0, z0, step, lamp, age)
    z = np.full((h, w), depth, np.float32)
    if age > 0:
        x, zz = np.meshgrid(x0 + np.arange(w) * step, z0 - np.arange(h) * step)
        points = np.stack((x, zz), -1)
        dx, dz = x - BURN["centre"][0], zz - BURN["centre"][1]
        u = np.clip((age - .34) / (BURN["t1"] - BURN["t"] - .34), 0, 1)
        spread = 1.78 * BURN["radius"] * u**2.42 - np.hypot(dx * .77, dz * 1.12)
        spread += .024 * np.sin(27 * zz + 11 * x) * np.sin(35 * x - 4 * zz)
        spread -= .020 * (1 - smooth(0., .12, u))
        burn = world.burn(points, spread, age, seed=44)
        hdr *= (burn.shade * (1 - .95 * burn.char))[..., None]
        rim_lamp = np.exp(-abs(spread) / .037) * (.051 + .032 * np.sin(15 * x + 25 * zz)**2)
        hdr += rim_lamp[..., None] * (1 - burn.hole[..., None]) * [1., .26, .052]
        hdr += burn.rim[..., None] * COAL * 4.4
        if burn.hole.max() > 0:
            hdr *= 1 - burn.hole[..., None]
            back = alley(size)
            reveal = .38 + .62 * smooth(.47, BURN["t1"] - BURN["t"], age)
            hdr += back * (reveal * burn.hole[..., None])
            smoke = np.exp(-np.abs(spread + .027 * np.sin(23 * x - 7 * age)) / .068)
            smoke *= burn.hole * (.28 + .72 * np.sin(22 * x + 17 * zz - age * 4)**2)
            hdr *= 1 - smoke[..., None] * .24
            hdr += smoke[..., None] * [.032, .013, .0046]
            hdr += (burn.hole * np.exp(np.minimum(spread, 0) / .052) * .005)[..., None] * [1., .28, .06]
            hdr += burn.flakes[..., None] * [.046, .015, .005]
            z = np.where(burn.hole > .5, depth + 3.0, depth - burn.lift).astype(np.float32)
        cinders(hdr, z, cam, t)
    if age < .035:
        if age > 0:
            tip = tip + np.array([.7, 1.8]) * age
        p = brush(hdr, z, cam, tip, size)
        p[1] -= .005
        spark(hdr, z, cam, p, key["r"] * .77, 16.)
    elif age > .7:
        spark(hdr, z, cam, key["pos"], key["r"] * .46, 14. * smooth(.70, 1.10, age))
    return Frame(hdr, z)
