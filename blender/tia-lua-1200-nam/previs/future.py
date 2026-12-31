"""Storyboard sets of what comes next: S22 to S28."""
from functools import lru_cache

import numpy as np

from film import Puffs, Segments, camera_at, sample, spark_at

from .scene import Light, Scene, colour, dots, join, lines, mist, noise, rays, rnd, smooth
from .raster import stars
from .shapes import Mesh, ball, beam, box, ground, person, pillar, quad, ridge, tube

DARK = (.018, .017, .020)
LIVING = np.array([.45, .95, 1.30])


@lru_cache(1)
def _quiet_river():
    """One place for S22 and S23: a narrow jetty on still water, red paper of spent crackers, reeds on the left."""
    rng = np.random.default_rng(81)
    bits = []
    for _ in range(620):
        x, y, a = rng.uniform(-5.5, 5.5), rng.uniform(-7, 13), rng.uniform(0, 6.28)
        r = rng.uniform(.010, .030)
        if -.62 < x < .82 and y < .8 or np.hypot(x + .9, y - 1.6) < .10:
            continue
        c, d = np.array([np.cos(a), np.sin(a), 0]) * r, np.array([-np.sin(a), np.cos(a), 0]) * r * .5
        p = np.array([x, y, .003])
        bits += [quad(p - c - d, p + c - d, p + c + d, p - c + d, (.40, .04, .03) if rng.uniform() < .7 else (.45, .34, .15))]
    wood = (.07, .05, .035)
    jetty = [box((-.55, y, .345), (.75, y + .19, .40), np.array(wood) * rng.uniform(.75, 1.25)) for y in np.arange(-8, .5, .2)] + [box((x - .04, -8, .27), (x + .04, .68, .345), wood) for x in (-.48, .68)] + [pillar((x, y, -1), .055, 1.55 if y > 0 else 1.34, wood, sides=8) for x in (-.5, .7) for y in (-6.5, -4.5, -2.5, .55)]
    reeds = []
    for _ in range(130):
        x, y, h, a = rng.uniform(-4.6, -2.0), rng.uniform(-2.5, 7.5), rng.uniform(.9, 1.9), rng.uniform(-.25, .25)
        reeds.append(tube([(x, y, 0), (x + .3 * a * h, y, .6 * h), (x + a * h, y + .1, h)], [.008, .006, .002], (.05, .055, .035), sides=4))
        if rng.uniform() < .35:
            reeds.append(tube([(x + .75 * a * h, y + .06, .84 * h), (x + .9 * a * h, y + .08, .95 * h)], [.016, .016], (.07, .045, .025), sides=6))
    far = [box((-900, 110, -1), (900, 700, 2), (.03, .034, .034)), ridge(300, 26, 900, (.022, .026, .032), 82), ridge(700, 80, 2400, (.030, .034, .046), 83)]
    return join(ground(3000, 0, (.02, .025, .03), water=True), far, bits, jetty, reeds)


def _two(child=9.0, old=9.0):
    """An old man and a child at the end of the jetty, seen from behind. The two of S14, in one picture. child, old: how far each lifts the outer arm."""
    return join(person((.17, 0, .40), 178, 1.64, False, DARK, (old, 13), lean=3), person((-.24, .03, .40), 184, 1.08, False, DARK, (24, child)))


def s22(t, s):
    return Scene(join(_quiet_river(), _two()), smoke=mist(36, (-17, 15), (13, 49), (1.0, 9), 5.5, .12, 84, (.35, 0, .02), t - 82.5))


# ------------------------------------------------------------------------------------------------------------------------------ S23 fireworks without noise
def _flower(at, r, age, tint, beat, pull):
    """A silent bloom: threads that open from a heart like a jellyfish, breathe with the heartbeat and never fall. pull: how far their ends lean towards a hand, in metres."""
    if age <= 0:
        return None
    n, m = 90, 9
    open_ = 1 - np.exp(-age / .9)
    a = 2 * np.pi * (np.arange(n) + .5) / n * 13 % (2 * np.pi)
    lift = np.arccos(1 - 1.25 * (np.arange(n) + .5) / n)
    u = np.linspace(.04, 1, m + 1)[None]
    R = r * open_ * (1 + .10 * beat)
    droop = .55 * u ** 2.2 * lift[:, None]
    e = lift[:, None] + droop + .10 * np.sin(1.4 * age + 5 * u + a[:, None])
    p = np.stack([R * u * np.sin(e) * np.cos(a)[:, None], R * u * np.sin(e) * np.sin(a)[:, None], R * u * np.cos(e) * .85], -1) + np.asarray(at, float)
    p = p + pull * (u ** 2)[..., None]
    mix = (u[:, 1:] ** 1.3)[..., None]
    rgb = tint * (1 - mix) + np.array([.55, .35, 1.25]) * mix
    glow = (.25 + .75 * np.exp(-((u[:, 1:] - (age * .55) % 1.3) / .16) ** 2) + 1.1 * beat)[..., None]
    e = np.broadcast_to(rgb * glow, (n, m, 3)) * r * r * .0105 * smooth(0, .5, age)
    return Segments.join([lines(p, e.reshape(-1, 3).reshape(n, m, 3), .010 * r), dots(p[:, -1], np.array([.8, 1.1, 1.3]) * r * r * .022 * (1 + 1.5 * beat) * open_, .016 * r)])


TINTS = {"blue": LIVING, "rose": np.array([1.2, .55, .75]), "gold": np.array([1.15, .85, .40])}


def heartbeat(t, beats):
    return sum(k * np.exp(-max(t - b - d, 0) / .16) * (t >= b + d) for b in beats for d, k in ((0, 1.0), (.24, .55)))


def s23(t, s):
    child, old = smooth(89.8, 90.8, t), smooth(91.4, 92.6, t)
    hands = [(np.array([-.62, -.05, 1.52]), child), (np.array([.72, -.06, 1.78]), old)]
    b = heartbeat(t, s["beats"])
    hold = 1 - .55 * smooth(s["beats"][0] - .35, s["beats"][0], t) * (1 - min(b, 1))     # between two beats the whole sky holds its breath
    seg, lamps = [], []
    for k, f in enumerate(s["flowers"]):                                              # the first one opens where the spark arrives
        r, t0 = f["r"], f["t"]
        p = np.array(f["pos"], float) + np.array([0, 0, .16 * r * (1 - np.exp(-max(t - t0, 0) / 2.5))])
        pull = sum((h - p) / np.linalg.norm(h - p) * r * up * w for (h, up), w in zip(hands, (.42, .26) if k % 2 == 0 else (.18, .42)))
        tint = TINTS[f["colour"]] * hold
        seg.append(_flower(p, r, t - t0, tint, b, pull))
        if t > t0:
            lamps.append(Light(p, tint * r * r * (1.2 + 1.6 * b) * smooth(t0, t0 + .6, t), r * .6))
    i = np.arange(260)                                                                # sparks that rise out of the water without sound
    age = (t - 88.6 - 5.5 * rnd.uniform(91, i, 1))
    on = age > 0
    p = np.stack([(rnd.uniform(91, i, 2) - .5) * 34, 1.5 + 44 * rnd.uniform(91, i, 3) ** 1.6, .5 * age + .25 * np.sin(2 * age + i)], -1)[on]
    seg.append(dots(p, LIVING * .010 * hold, .012))
    return Scene(join(_quiet_river(), _two(9 + 118 * child, 9 + 84 * old)), Segments.join(seg), lamps)


# ----------------------------------------------------------------------------------------------------------------------------- S24 up, out of the air
EARTH = 6371e3


def _sphere(o, d, r):
    """Distance to a ball of radius r about the origin; inf when missed."""
    b, c = (o * d).sum(-1), (o * o).sum(-1) - r * r
    q = b * b - c
    far = np.where(q > 0, -b - np.sqrt(np.maximum(q, 0)), np.inf)
    return np.where(far > 0, far, np.inf)


def s24(t, s):
    def sky(cam, size):
        d = rays(cam, size)
        h = cam.pos[2]
        o = np.array([0, 0, EARTH + h])
        hit = _sphere(o, d, EARTH)
        near = np.sqrt(np.maximum((o * o).sum() - ((o * d).sum(-1)) ** 2, 0)) - EARTH       # height of the point of the ray nearest to the ground
        near = np.where((o * d).sum(-1) > 0, h, near)
        air = np.exp(-np.maximum(near, 0) / 8.5e3)
        thick = np.where(np.isfinite(hit), 1.0, air)
        limb = np.exp(-np.abs(near) / 1.3e4)[..., None]
        out = np.array([.020, .034, .075]) * (thick * (.25 + .75 * np.exp(-h / 3e4)))[..., None] + limb * np.array([.10, .30, .62]) * .55 * smooth(1.2e4, 9e4, h)
        out += (stars(d) * (1 - np.minimum(thick, 1)) * smooth(5.0e3, 1.6e4, h) * 1.1)[..., None]
        g = np.isfinite(hit) & (h > 1.2e4)
        if g.any():                                                                        # towns: lights in clusters, dark sea between them
            q = o + d[g] * hit[g][:, None]
            town = smooth(.50, .66, noise(q / 7.0e4, 9, 4)) * smooth(.55, .85, noise(q / 3.4e3, 10, 3)) * np.exp(-hit[g] / 7e5)
            town = town * smooth(.06, .20, np.abs(d[g] @ cam.right)) * (1 - smooth(2.5e5, 5e5, hit[g]))      # open sea under the fan, coasts left and right
            out[g] += (town * smooth(1e4, 4e4, h))[:, None] * np.array([1.0, .55, .20]) * .9
        high = smooth(1.0e4, 4.0e4, h)
        for deck, dens, k in ((9.5e3, .95, 0), (6.0e3, .8, 5)):                             # cloud decks; the camera breaks through the upper one
            if h < deck:
                far = -((o * d).sum(-1)) + np.sqrt(np.maximum(((o * d).sum(-1)) ** 2 - (o * o).sum() + (EARTH + deck) ** 2, 0))
            else:
                far = _sphere(o, d, EARTH + deck)
            ok = np.isfinite(far) & (far < 6e5)
            q = np.zeros(d.shape)
            q[ok] = (o + d[ok] * far[ok][:, None])
            c = np.zeros(ok.shape)
            p = q[ok] * np.array([1, 1, 0])
            field = smooth(.44, .64, noise(p / 6.0e4 + k, 13 + k, 5))                      # seen from high up clouds stand together in fields, with the sea between them
            c[ok] = smooth(.46, .70, noise(p / (2600.0 + 9000.0 * high) + k, 3 + k, 5)) * (1 - high + high * field) * np.exp(-far[ok] / (2.4e5 + 4e5 * high)) * dens
            out = out * (1 - c[..., None]) + c[..., None] * np.array([.10, .115, .17]) * (1.0 if h < deck else 1.5 - .9 * high)
        return out

    m = s["meteors"]
    n, last = m["count"], m["count"] * 6 // 13                                            # pairs first, from the middle outwards, then the rest all at once: a fan
    side = np.array([(-1) ** k * (k // 2 + .6) * 5.6 for k in range(n - last)] + list(np.linspace(-37, 37, last)))
    at = np.array([m["t0"] + .16 * (k // 2 * 2 + k % 2 * .5) for k in range(n - last)] + [m["full"] + .0022 * a * a / 10 for a in np.linspace(-37, 37, last)])
    seg = []
    pal = [colour(c) for c in ("white", "gold", "pink", "violet", "teal", "green")]
    cam = camera_at(s, t)
    for k in range(n):
        head = (t - at[k]) / 1.05
        if 0 < head < 1:
            near, a = rnd.uniform(95, np.array([k]), 4)[0], np.radians(side[k])
            dist, reach = 9e3 + 5e4 * near, .92 + .30 * rnd.uniform(95, np.array([k]), 2)[0]
            u = np.maximum(.12 + head ** .8 * reach - np.linspace(0, .62, 25) * min(1, 2 * head), .05)
            px, py = u * np.sin(a) * .92, .66 - u * np.cos(a)                              # all of them come from one point above the picture and end below the horizon
            p = cam.pos + dist * (cam.forward + px[:, None] * cam.right + py[:, None] * cam.up)
            fade = np.linspace(1, 0, 24) ** 1.5 * np.minimum(1, 5 * head) * smooth(1.0, .72, head)
            seg.append(lines(p[None], (pal[min(5, int(abs(side[k]) / 6.2))][None] * fade[:, None] * dist ** 2 * 3.4e-4)[None], dist * (.0017 - .0008 * near)))
            seg.append(lines(p[None, :2], (np.ones((1, 3)) * smooth(1.0, .72, head) * dist ** 2 * 8e-4)[None], dist * .0017))          # the white head
    i = np.arange(210)                                                                    # scraps of cloud that rush past the lens until it is through
    a, r = 6.28 * rnd.uniform(96, i, 1), 60 + 420 * rnd.uniform(96, i, 2) ** 1.4
    z = 1950 + 7500 * rnd.uniform(96, i, 3) ** .8
    near = z > cam.pos[2] - 50
    wisp = Puffs(np.stack([r * np.cos(a), r * np.sin(a) + 40, z], -1)[near], (40 + 90 * rnd.uniform(96, i, 4))[near], (.25 + .35 * rnd.uniform(96, i, 5))[near], i[near] * 1.0)
    seed = spark_at(s, t)
    lamp = [Light(seed["pos"], LIVING * 900, 12)]                                           # the seed lights them blue from inside
    return Scene(Mesh.of(np.zeros((0, 3, 3))), Segments.join(seg), lamp, sky=sky, smoke=wisp if near.any() else None)


# -------------------------------------------------------------------------------------------------------------------------- S25 New Year goes round the Earth
R25 = 6.371


def s25(t, s):
    def sky(cam, size):
        d = rays(cam, size)
        hit = _sphere(cam.pos, d, R25)
        out = np.zeros(d.shape)
        out += stars(d)[..., None]
        g = np.isfinite(hit)
        q = cam.pos + d[g] * hit[g][:, None]
        n = q / R25
        land = smooth(.50, .56, noise(n * 2.6, 14, 5))
        cloud = smooth(.52, .78, noise(n * 5.0 + .02 * t, 21, 5))
        town = smooth(.60, .92, noise(n * 9.0, 33, 3)) * smooth(.62, .80, noise(n * 70.0, 34, 3)) * land * (1 - .8 * cloud) * 1.6
        mu = np.clip(-(d[g] * n).sum(-1), 0, 1)
        c = np.array([.006, .010, .022]) * (1 - land)[:, None] + np.array([.012, .012, .012]) * land[:, None] + cloud[:, None] * np.array([.016, .019, .028])
        out[g] = c * (.35 + .65 * mu)[:, None] + town[:, None] * np.array([1.0, .52, .18]) * .9 + ((1 - mu) ** 4)[:, None] * np.array([.10, .30, .60]) * .9
        near = np.sqrt(np.maximum((cam.pos ** 2).sum() - ((cam.pos * d).sum(-1)) ** 2, 0)) - R25
        near = np.where((cam.pos * d).sum(-1) > 0, 9, near)
        out += (np.exp(-np.clip(near, 0, 9) / .055) * (~g))[..., None] * np.array([.12, .36, .72])
        return out

    mid = s["midnight"]
    width = mid["to"] - mid["from"]                                                       # longitude where it is midnight now moves west
    front = np.radians(sample([mid["t0"], mid["t1"]], [mid["from"], mid["to"]], t))
    n = mid["count"]
    k = np.arange(n)
    lon = np.radians(mid["from"] + width * (k + .5) / n)
    lat = np.radians(-6 + 62 * rnd.uniform(97, k, 1))
    seg = []
    wave = [TINTS["gold"], TINTS["rose"], (1.10, 1.0, .92), (.78, .58, 1.25), LIVING, (.45, 1.10, .95)]   # pale colours, east to west; the salts wait for S26
    at, off = np.linspace(-.5, n - .5, len(wave)), 3 * (rnd.uniform(99, k, 1) - .5)
    for j in k:
        age = (front - lon[j]) / np.radians(width) * (mid["t1"] - mid["t0"])
        if age <= 0:
            continue
        up = np.array([np.cos(lat[j]) * np.cos(lon[j]), np.cos(lat[j]) * np.sin(lon[j]), np.sin(lat[j])])
        a = np.cross(up, [0, 0, 1.0])
        a /= np.linalg.norm(a)
        b = np.cross(up, a)
        m = 74
        d = rnd.sphere(m, 100 + int(j), .4)
        size = (.26 + .36 * rnd.uniform(98, np.array([j]), 1)[0]) * (1 - np.exp(-age / .28))
        u = np.linspace(.35, 1, 5)[None, :, None]
        v = d[:, 0:1, None] * a + d[:, 1:2, None] * b + np.abs(d[:, 2:3, None]) * up * .8
        p = up * R25 * 1.004 + (v * u) * size
        fade = np.exp(-age / 1.1) * np.linspace(.3, 1, 4)[None, :, None]
        seg.append(lines(p, np.broadcast_to(sample(at, wave, j + off[j]) * fade, (m, 4, 3)) * .17, .006))
        seg.append(dots([up * R25 * 1.01], np.array([1, .95, .85]) * (30 * np.exp(-age / .10) + .5 * np.exp(-age / .8)), .03))
    return Scene(Mesh.of(np.zeros((0, 3, 3))), Segments.join(seg), sky=sky)


# ------------------------------------------------------------------------------------------------------------------------------------------ S26 going home
def s26(t, s):
    ig = s["ignite"]
    age = t - ig["t"]

    def sky(cam, size):
        w, h = size
        k = 2                                                                             # the cloud is soft: half size is enough
        d = rays(cam, (w // k, h // k))
        out = np.zeros(d.shape)
        far = stars(d, 80)[..., None] * np.array([.9, .95, 1.1]) * 1.3
        o = cam.pos
        T = np.ones(d.shape[:2])
        front = 6.2 * (1 - np.exp(-max(age, 0) / 1.5)) if age > 0 else 0
        c0 = np.array(ig["pos"])
        sp = spark_at(s, t)
        for q in np.linspace(5.0, 18.0, 15):                                              # a few slices through the dark cloud
            p = o + d * q
            body = np.exp(-((p[..., 0] / 7.5) ** 2 + (p[..., 1] / 4.5) ** 2 + (p[..., 2] / 5.0) ** 2))
            n = noise(p * .62, 41, 5)
            dens = smooth(.42, .85, n * (.55 + .75 * body)) * .55
            rr = np.linalg.norm(p - c0, axis=-1)
            glow = np.zeros(d.shape)
            if age > 0:
                pal = [(colour("red"), .98, .10), (colour("green"), .72, .09), (colour("blue"), .46, .10), (np.array([1.0, .75, .45]), .10, .12)]
                rag = rr * (1 + .55 * (n - .5))
                for c, at, wd in pal:
                    glow += c * np.exp(-((rag - at * front) / (wd * front + .05)) ** 2)[..., None]
                glow *= (.25 + 1.6 * n ** 2)[..., None] * 1.5
                glow += np.array([1.0, .8, .6]) * (np.exp(-rr / (.25 + .3 * front)) * 2.2 * np.exp(-age / .5))[..., None]
            if sp is not None and sp["power"] > 0:
                glow += np.array([.5, .75, 1.0]) * (.05 / (.10 + ((p - sp["pos"]) ** 2).sum(-1)) * dens * 2)[..., None]
            out += T[..., None] * (glow * (.12 + dens)[..., None] * .55 + dens[..., None] * (np.array([.010, .006, .018]) + np.array([.012, .000, -.004]) * smooth(-3, 4, p[..., 0] + 2 * n)[..., None]))
            T *= 1 - np.clip(dens * (1 if age < 0 else np.exp(-max(age, 0) * .5)), 0, .95)
        for j, g in enumerate(s["glows"]):                                                # small clouds that take the colour of the spoken word as the spark goes by
            level = smooth(g["t"] - .12, g["t"] + .16, t) * (.42 + .58 * np.exp(-max(t - g["t"] - .16, 0) / .9)) * (1 - smooth(107.4, 107.9, t))
            if level <= 0:
                continue
            c, at = np.array(g["pos"]), float(cam.view(np.array(g["pos"]))[2])
            for q in np.linspace(-.8, .8, 5):
                p = o + d * (at + q * g["r"])
                near = ((p - c) ** 2).sum(-1) / g["r"] ** 2
                n = noise(p * (1.5 / g["r"]), 61 + j, 5)
                veil = np.exp(-near * 2.2) * smooth(.40, .82, n * (.75 + .5 * np.exp(-near * 3)))
                tint = colour(g["colour"]) * smooth(.9, .2, near)[..., None] + colour(g["rim"]) * smooth(.15, .8, near)[..., None]
                out += (veil * level)[..., None] * tint * .85
        out += far * T[..., None]
        import cv2
        return cv2.resize(out.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
    seg = None
    if age > 0:                                                                           # threads that become the arms of the sparkler in the next shot
        n, m = 260, 14
        k = np.arange(n)
        d = rnd.sphere(n, 55, .9)
        front = 6.2 * (1 - np.exp(-age / 1.5)) * (.72 + .36 * rnd.uniform(56, k, 2))[:, None, None]
        u = np.linspace(.10, 1.0, m + 1)[None, :, None]
        turn = 6.28 * rnd.uniform(56, k, 1)[:, None, None]
        sway = u * (.05 * np.sin(9 * u + turn) + .03 * np.sin(23 * u + 2 * turn))
        p = np.array(ig["pos"]) + (d[:, None] * u + sway * np.roll(d, 1, 1)[:, None] + sway * np.cos(turn) * np.roll(d, 2, 1)[:, None]) * front
        w = np.linspace(0, 1, m)[:, None]                                                  # copper in the heart, then barium, strontium outside
        c = colour("blue") * np.clip(1 - 2.6 * w, 0, 1) + colour("green") * np.clip(1 - np.abs(w - .52) * 3.4, 0, 1) + colour("red") * np.clip(2.6 * w - 1.6, 0, 1) + np.array([.10, .07, .05])
        seg = lines(p, np.broadcast_to(c * (.3 + .7 * w), (n, m, 3)) * .035 * smooth(0, .3, age), .004)
    return Scene(Mesh.of(np.zeros((0, 3, 3))), seg, sky=sky)


# ------------------------------------------------------------------------------------------------------------------------------- S27, S28 the last seconds
HOME = np.array([1.0, .56, .24])


@lru_cache(1)
def _yard():
    """A small house on the last night of the year: lit windows, the family inside, a kumquat tree, red paper beside the door, a string of bulbs. All of it far out of focus."""
    rng = np.random.default_rng(88)
    wall, wood, y = (.26, .20, .13), (.05, .032, .022), 8.6
    house = [box((-4.6, y, 0), (4.6, y + .3, 2.5), wall), quad((-5.2, y - 1.0, 2.35), (5.2, y - 1.0, 2.35), (4.6, y + 2.6, 3.7), (-4.6, y + 2.6, 3.7), (.13, .05, .035))]
    house += [quad((a, y - .02, low), (b, y - .02, low), (b, y - .02, 2.05), (a, y - .02, 2.05), wood, HOME * g) for a, b, low, g in ((-.52, .52, .03, 1.5), (-2.75, -1.35, .9, 1.15), (1.35, 2.75, .9, 1.3))]
    house += [box((x - .035, y - .08, .9), (x + .035, y - .02, 2.05), wood) for x in (-2.05, 2.05)]
    house += [quad((x - .09, y - .05, .75), (x + .09, y - .05, .75), (x + .09, y - .05, 1.95), (x - .09, y - .05, 1.95), (.6, .03, .02), (.30, .016, .010)) for x in (-.80, .80)]
    family = [person((.10, y - .35, 0), 8, 1.58, False, DARK, (14, 30)), person((-.26, y - .5, 0), -12, 1.02, False, DARK, (12, 60)), person((-1.75, y - .1, 0), 10, 1.66, False, DARK, (12, 14)), person((2.35, y - .1, 0), -14, 1.52, False, DARK, (16, 12))]
    x, d = 1.18, 6.0
    tree = [pillar((x, d, 0), .20, .36, (.20, .035, .03), sides=14, top=.27)]
    for _ in range(80):
        h, a = rng.uniform(), rng.uniform(0, 6.28)
        r = .50 * (1 - h) ** .8 + .05
        tree.append(ball((x + r * np.cos(a), d + r * np.sin(a), .5 + 1.15 * h), .10, (.030, .055, .018), (.008, .014, .003), 5))
    for _ in range(64):
        h, a = rng.uniform() ** 1.2, rng.uniform(3.0, 6.4)
        r = .54 * (1 - h) ** .8 + .09
        tree.append(ball((x + r * np.cos(a), d + r * np.sin(a), .5 + 1.15 * h), .036, (.8, .33, .03), (.55, .20, .012), 5))
    u = np.linspace(0, 1, 17)
    bulbs = [ball((-4.4 + 8.8 * k, 6.6, 2.62 - 1.15 * k * (1 - k)), .032, DARK, HOME * 9, 5) for k in u]
    return join(ground(60, 0, (.15, .115, .085)), house, family, tree, bulbs)


def _stick(tip):
    tip = np.asarray(tip, float)
    grip = np.array([.055, .05, .90])                                       # held from above: the wire hangs down, its lower end burns
    hand = join(ball(grip, .036, (.30, .19, .14), detail=12, squash=(1, 1.2, .9)), [tube([grip + (k * .012, -.02, .012 - .012 * j), grip + (.004, -.045, .010 - .014 * j)], [.010, .009], (.32, .20, .15), sides=7) for j, k in enumerate((-1, 0, 1, 2))], tube([grip, grip + (.20, .28, -.02), grip + (.42, .62, .16)], [.032, .045, .06], (.05, .045, .06), sides=10))
    return join(beam(grip + (0, 0, .02), tip, .0014, (.25, .25, .26)), hand)


def s27(t, s):
    tip = spark_at(s, t)["pos"]
    folk = [person((.60, .22, .02), -66, 1.64, False, DARK, (16, 24), lean=5, sit=True), person((-.24, -.62, .02), 163, 1.10, False, DARK, (16, 18), lean=7, sit=True)]          # the old man holds it, the child watches, its back to us
    stool = [box((x - r, y - r, 0), (x + r, y + r, h), (.08, .055, .035)) for x, y, r, h in ((.60, .22, .19, .44), (-.24, -.62, .13, .28))]
    live = 1 - smooth(112.4, 113.0, t)
    lights = [Light(tip + (0, -.02, .02), np.array([1.0, .62, .30]) * (.30 * live + .012) * (1 + .15 * np.sin(31 * t)), .05), Light(np.array([0, 7.7, 1.5]), HOME * 2.6, .8)]
    return Scene(join(_yard(), folk, stool, _stick(tip)), lights=lights, smoke=mist(9, (-.1, .1), (0, .1), (1.05, 1.5), .10, .05, 89, (.02, 0, .03), t - 109))


def s28(t, s):
    """The last bead lets go of the wire and falls through the dark; the camera falls with it."""
    return Scene(_stick(np.array(s["spark"][0]["pos"]) - np.array([0, 0, .0021])))
