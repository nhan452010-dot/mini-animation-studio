"""Mulberry paper, written in soot ink and opened from behind by fire."""
from functools import lru_cache

import cv2
import numba as nb
import numpy as np

from film import Frame, Segments, camera_at, shot, spark_at
from kits import world
from kits.look import api as look
from kits.pyro import grains
from kits.pyro.palette import black_body
from previs.past import PLACE, STROKES, _next_picture

S = shot("S04")
BURN = S["burn"]
HANDOFF = shot("S05")
WORD_END = 18.4                                                       # the characters let go of the paper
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
def alley(size, quality):
    from run import real

    completed = real("S05")
    if completed is None:
        return provisional_alley(size)
    return completed.frame(HANDOFF["t0"], size, quality).hdr

def provisional_alley(size):
    """Give the storyboard's practical lamps and red paper some surface until S05 lands."""
    plate = _next_picture(size).copy()
    w, h = size
    yy, xx = np.ogrid[:h, :w]
    r, g, b = cv2.split(plate)
    lantern = ((r > .25) & (g < .22 * r) & (b < .15 * r)).astype(np.uint8)
    count, labels, bounds, centres = cv2.connectedComponentsWithStats(lantern)
    for k in range(1, count):
        left, top, width, height, area = bounds[k]
        if area < 8:
            continue
        cx, cy = centres[k]
        sy, sx = np.ogrid[top:top + height, left:left + width]
        u, v = (sx - cx) / width, (sy - cy) / height
        rib = np.sin((u + .33 * u * v**2) * 36 + .7 * v)
        shading = (1 - .59 * np.minimum(1., 2 * np.hypot(u, v))) * (1 - .35 * np.maximum(0., rib)**5)
        shading *= .78 + .25 * np.exp(-((v + .18) / .22)**2)
        mask = labels[top:top + height, left:left + width] == k
        region = plate[top:top + height, left:left + width]
        region[mask] *= shading[mask, None]
    window = (r > .30) & (g >= .22 * r)
    perspective = (xx - w / 2) / w
    lattice = np.maximum(np.cos(xx / h * 93), np.cos((yy + .24 * xx * np.sign(perspective)) / h * 87))
    shading = .51 + .19 * np.sin(22 * perspective + yy / h * 7)**2 + .30 * (1 - np.maximum(0., lattice)**14)
    plate[window] *= shading[window, None]
    haze = np.exp(-((yy / h - .50) / .28)**2 - ((xx / w - .49) / .34)**2)
    plate += haze[..., None] * [.0062, .0028, .0015]
    cam = camera_at(HANDOFF, HANDOFF["t0"])
    cue = HANDOFF["pyro"][0]
    start, end = np.asarray(cue["pos"]), np.asarray(cue["along"])
    focal = cam.focal(h)
    # The paper tubes share S05's strand and catch the nearest lantern.
    for i in range(1, 131):
        point = start + (end - start) * i / 130
        spin = i * 2.4
        tip = point + .045 * np.array([np.cos(spin), .30, np.sin(spin)])
        a, b, depth = cam.project([point, tip], size)
        if min(depth) <= .32:
            break
        p, q = [tuple(np.rint(v).astype(int)) for v in np.stack([a, b], -1)]
        width = max(1, round(.022 * focal / depth[0]))
        bright = .34 + .66 * np.exp(-((i - 5) / 5)**2)
        cv2.line(plate, p, q, (bright * .13, bright * .018, bright * .012), width)
        if width > 3:
            fold = max(1, width // 4)
            cv2.line(plate, (p[0], p[1] - fold), (q[0], q[1] - fold), (bright * .27, bright * .052, bright * .027), fold)
            cv2.circle(plate, q, max(1, width // 4), (bright * .055, bright * .011, bright * .005), -1)
    return cv2.GaussianBlur(plate, (0, 0), max(.55, h / 584))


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
    fx, fy = x - i, y - j
    u, v = smooth(0., 1., fx), smooth(0., 1., fy)
    g = np.empty(4)
    for k in range(4):
        di, dj = k & 1, k >> 1
        turn = 6.2831853 * hash_cell(i + di, j + dj, seed)
        g[k] = np.cos(turn) * (fx - di) + np.sin(turn) * (fy - dj)
    n = (g[0] * (1 - u) + g[1] * u) * (1 - v) + (g[2] * (1 - u) + g[3] * u) * v
    return min(1., max(0., .5 + .78 * n))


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
            ex, ez = dx - a * u, dz - b * u
            d = np.sqrt(1.35 * (.7071 * (ex + ez)) ** 2 + .78 * (.7071 * (ex - ez)) ** 2) - r0 - (r1 - r0) * u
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
            width = .0165 if char == "火" else .0112
            m = max(2, int(np.ceil((u1 - u0) * 16)) + 1)
            uu = np.linspace(u0, u1, m)
            # A soft brush: pressed down, lifted, pressed once more, drawn off.
            press = .74 + .30 * np.exp(-(uu / .16) ** 2) + .17 * np.exp(-((uu - .84) / .15) ** 2)
            rr = width * press * (1 - .62 * np.clip((uu - .88) / .12, 0, 1) ** 1.5)
            pts = p + (tip - p) * np.linspace(0, 1, m)[:, None]
            for e in range(m - 1):
                stamp(stroke, pts[e], pts[e + 1], rr[e], rr[e + 1], reach, x0, z0, step)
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
            depth = .66 + .27 * pulp + .11 * fibre + .52 * strand
            ripple = noise(x * 4.3, z * 6., 8)
            fox = noise(x * 28 + 2 * pulp, z * 39, 18) ** 4 * noise(x * 7, z * 8, 7) ** 2
            side = .010 + .40 * np.exp(-((x + .29) / .37) ** 2 - ((z - .01 + .27 * x) / .36) ** 2)
            side *= .33 + .68 * ripple
            side *= .61 + .39 * np.exp(-((z + .14 + .5 * x) / .21) ** 2)
            side *= 1. - .62 * smooth(.19, .63, x + .29 * z)
            across_page = np.exp(-((z + .86 * x - .338) / .065)**2 - ((x - .32) / .23)**2)
            side += .42 * across_page * (.68 + .32 * ripple)
            lit = side * depth * (1. - .68 * fox)
            ruling = abs((x + .21 + .0012 * (pulp - .5)) % .42 - .21)
            cinnabar = (1. - smooth(.0005, .0024, ruling)) * (.28 + .56 * fibre + .13 * pulp)
            bleed = 1. - smooth(-.0007, .0023, ink[i, j] + .0018 * (fibre - .5) - .0045 * strand)
            lacquer = (.006 + .14 * max(0, strand)) * smooth(.39, .94, cross) * (.36 + side * 4)
            glow = np.exp(-((x - lamp[0]) ** 2 + (z - lamp[1]) ** 2) / .0030) * lamp[2]
            temperature = heat[i, j] + strand * .0018
            travelling = noise(x * 151 + .9 * age, z * 121 - 12.1 * age, 31)
            speck = noise(x * 493 - 9 * age, z * 446 + 5 * age, 32)
            coal = np.exp(-((temperature + .002) / .0052) ** 2)
            coal *= .045 + 3.9 * smooth(.36, .80, travelling * .45 + speck * .28 + fibre * .27) ** 2
            coal *= 1 - smooth(.32, .67, age)
            char = .72 * (1 - smooth(.001, .011, temperature)) * smooth(.08, .47, age)
            lit *= (1 - char) * (1 - .24 * smooth(.10, .34, age))
            firelight = .043 * np.exp(-max(0., temperature) / .006) * (1 - smooth(.32, .67, age))
            hdr[i, j, 0] = lit * (1 - .23 * cinnabar) * (1 - .986 * bleed) + bleed * lacquer + .73 * glow + coal * 2.6 + firelight
            hdr[i, j, 1] = lit * .67 * (1 - .80 * cinnabar) * (1 - .981 * bleed) + bleed * lacquer * .72 + .29 * glow + coal * .70 + .24 * firelight
            hdr[i, j, 2] = lit * .38 * (1 - .78 * cinnabar) * (1 - .975 * bleed) + bleed * lacquer * .51 + .08 * glow + coal * .107 + .042 * firelight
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
            np.array([1., .58, .20]), np.array([1., .32, .047]), np.full(count, .20),
            age, .16, 1 / 60, cam.pos * scale, 800 + k, near=62, most=150, scatter=4.8, grain=.014, metal=.04, short=1.0,
        )
        if not len(grains_out.a):
            continue
        a, b = grains_out.a / scale, grains_out.b / scale
        rgb = grains_out.rgb * [.62, .50, .12]                     # gold, like the sparks of S05 behind the paper
        needles = Segments(a, b, rgb * .060, grains_out.r / (scale * 3.0), np.full(len(a), 2, np.uint8))
        heads = Segments(a, a, rgb * [.016, .010, .003], grains_out.r / (scale * 2.6))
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
        spread += .019 * smooth(.385, .433, age)
        spread -= .027 * (1 - smooth(.351, .437, age))
        # The right-hand margin holds the ink label until its last beat, then peels away.
        release = smooth(WORD_END - .012, WORD_END + .071, t)
        margin = .119 + .042 * np.sin(14 * zz + .8) + .013 * np.sin(37 * zz)
        margin += .48 * release + np.maximum(abs(zz - .13) - .22, 0)**2 * 8.0
        space = margin - x
        mixed = np.maximum(.0, .027 - abs(spread - space))
        spread = np.minimum(spread, space) - mixed**2 / .108
        burn = world.burn(points, spread, age, seed=44)
        hdr *= (burn.shade * (1 - .95 * burn.char))[..., None]
        rim_lamp = np.exp(-abs(spread) / .037) * (.051 + .032 * np.sin(15 * x + 25 * zz)**2)
        hdr += rim_lamp[..., None] * (1 - burn.hole[..., None]) * [1., .26, .052]
        hdr += burn.rim[..., None] * COAL * 4.4
        # Warm smoke rises in front of the sheet; a ragged edge still throws its own local light.
        drift = .030 * np.sin(38 * zz - 7 * age + np.sin(18 * x + 3 * age))
        veil = np.exp(-((x - .92 * (zz - .13) ** 2 - drift) / (.055 + .21 * age)) ** 2)
        veil *= np.exp(-((zz - .17 + .18 * (age - .4)) / .21)**2)
        veil *= (.16 + .84 * np.sin(49 * x + 21 * zz - 4 * age + 2 * np.sin(26 * zz))**4)
        veil *= smooth(.06, .31, age) * (1 - smooth(.62, 1.05, age))
        hdr *= 1 - veil[..., None] * .20
        hdr += veil[..., None] * [.034, .014, .006]
        if burn.hole.max() > 0:
            hdr *= 1 - burn.hole[..., None]
            back = alley(size, quality)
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
