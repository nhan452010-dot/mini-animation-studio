"""Storyboard sets of the past: S01 to S11. Real sizes in metres; plain shapes."""
from functools import lru_cache

import numpy as np

from .scene import Light, Scene, black_body, dots, join, mist, rnd, smooth
from .shapes import Mesh, ball, beam, box, ground, heap, person, pillar, quad, ridge, tube

WOOD, CLAY, PAPER, STONE = (0.10, 0.055, 0.030), (0.24, 0.13, 0.08), (0.62, 0.52, 0.36), (0.16, 0.15, 0.14)
DARK = (0.018, 0.016, 0.018)


# ---------------------------------------------------------------------------------------------------------------------------- S01 ember over the table
@lru_cache(1)
def _table():
    rng = np.random.default_rng(2)
    needles = [beam((0.03 + rng.normal(0, .018), 0.035 + rng.normal(0, .016), 0), (0.03 + rng.normal(0, .034), 0.035 + rng.normal(0, .03), rng.uniform(.02, .066)), .0035, (.82, .84, .88)) for _ in range(70)]
    script = [quad((-.345 + .022 * i, -.028, .0168), (-.337 + .022 * i, -.028, .0168), (-.337 + .022 * i, .095, .0168), (-.345 + .022 * i, .095, .0168), (.05, .04, .035)) for i in range(9)]
    honey = tube([(.14, .045, .034), (.14, .045, .32)], [.0042, .0022], (.75, .34, .03), (.05, .018, .001), 8)
    return join(
        box((-.9, -.42, -.05), (.9, .52, 0), WOOD),
        tube([(-.42, .12, 0), (-.42, .12, .09), (-.42, .12, .19)], [.105, .115, .062], CLAY, sides=20, caps=False), pillar((-.42, .12, .165), .055, .003, (.05, .02, .01), (2.6, .70, .10), 16),
        box((-.355, -.045, 0), (-.155, .11, .016), PAPER), script,
        heap((-.085, .035, 0), .056, .046, (.80, .64, .05)), needles,
        tube([(.14, .045, 0), (.14, .045, .012), (.14, .045, .040)], [.028, .044, .056], (.22, .20, .17), sides=22, caps=False), pillar((.14, .045, .012), .047, .020, (.78, .38, .04), sides=22), honey,
        tube([(.29, .025, 0), (.29, .025, .02), (.29, .025, .082)], [.046, .056, .070], STONE, sides=26, caps=False), pillar((.29, .025, .02), .062, .040, (.028, .026, .026), sides=26),
        quad((-2.4, 2.4, -.75), (2.4, 2.4, -.75), (2.4, 2.4, 2.2), (-2.4, 2.4, 2.2), (.26, .16, .10)))


def s01(t, s):
    alch = join(person((-.62, 1.25, -.75), 10, 1.66, True, DARK, (35, 25)), person((.10, 1.5, -.75), -12, 1.70, True, DARK, (48, 20)))
    return Scene(join(_table(), alch), lights=[Light(np.array([-.42, .12, .24]), np.array([1.0, .36, .07]) * .035, .05), Light(np.array([-.2, 2.0, .3]), np.array([1.0, .42, .12]) * .22, .3)],
                 smoke=mist(10, (-.5, -.35), (.10, .16), (.28, .75), .05, .05, 3))


# ---------------------------------------------------------------------------------------------------------------------------------- S02 grains catch fire
@lru_cache(1)
def _grains():
    n = 900
    i = np.arange(n)
    x, y = (rnd.uniform(8, i, 1) - .5) * .026, (rnd.uniform(8, i, 2) - .32) * .034
    r, what = .00028 + .00034 * rnd.uniform(8, i, 3), rnd.uniform(8, i, 4)
    out = []
    for a, b, c, k in zip(x, y, r, what):                                          # charcoal, specks of sulphur, needles of saltpetre
        tone, slim = ((.045, .042, .044), (1, 1, 1)) if k < .70 else ((.36, .26, .03), (.7, .7, .7)) if k < .84 else ((.34, .34, .36), (.35, 1.7, .45))
        out.append((np.array([a, b, c * .35]), c, ball((a, b, c * .35), c, tone, detail=7, squash=slim)))
    return out


def s02(t, s):
    f = s["front"]
    R = f["radius"] * np.clip((t - f["t"]) / f["seconds"], 0, 1.2) ** 1.5
    parts, seg = [ground(.08, 0, (.03, .028, .03))], []
    for k, (p, r, m) in enumerate(_grains()):
        d = np.hypot(p[0], p[1] - .0004)
        if d < R + .0008 * rnd.uniform(9, np.array([k]), 1)[0]:
            hot = np.exp(-max(R - d, 0) / .0035)
            parts.append(Mesh.of(m.tri, m.albedo, black_body(np.array(1500 + 1100 * hot)) * (.4 + 5 * hot)))
            if hot > .25:
                tint = np.array([.30, .22, 1.0]) if k % 3 else np.array([.75, .35, 1.0])       # sulphur burns blue, saltpetre lilac
                up = np.array([0, 0, .0009 + .0014 * rnd.uniform(9, np.array([k]), 3)[0]])
                seg.append(dots(p + up, tint * hot * 5e-7, .0009))
        else:
            parts.append(m)
    from film import Segments
    glow = [Light(np.array([0, 0, .001 + R * .4]), np.array([.8, .6, 1.0]) * 3e-5 * (R / .004) ** 2, max(R * .6, .0005))] if R > 0 else []
    return Scene(join(parts), Segments.join(seg), glow)


# ---------------------------------------------------------------------------------------------------------------------------------------- S03 the house
@lru_cache(1)
def _pine(x, y, h, r, seed):
    """A ragged conifer: skirts of branches, each one turned and cut a little differently."""
    rng = np.random.default_rng(seed)
    out = [tube([(x, y, 0), (x, y, h * .97)], [.035 * h * .5, .01], (.03, .024, .02), sides=6)]
    n = 13
    for k in range(n):
        u = k / n
        wide, z = r * (1 - u) ** .8, h * (.12 + .84 * u)
        m = 11
        a = 2 * np.pi * (np.arange(m) + rng.uniform(0, 1)) / m
        far = wide * rng.uniform(.62, 1.12, m)
        top = (x, y, z + .16 * h * (1 - .5 * u))
        for i in range(m):
            p, q = a[i], a[(i + 1) % m]
            tip = (x + far[i] * np.cos(p), y + far[i] * np.sin(p), z - .05 * h * (1 - u))
            dip = (x + .5 * wide * np.cos((p + q + (2 * np.pi if q < p else 0)) / 2), y + .5 * wide * np.sin((p + q + (2 * np.pi if q < p else 0)) / 2), z + .03 * h)
            nxt = (x + far[(i + 1) % m] * np.cos(q), y + far[(i + 1) % m] * np.sin(q), z - .05 * h * (1 - u))
            out.append(quad(top, tip, dip, nxt, (.022, .032, .024)))
    return join(out)


@lru_cache(1)
def _hill():
    trees = [_pine(x, y, h, r, i) for i, (x, y, h, r) in enumerate(
             ((-9, 3, 8, 2.2), (-12, 9, 10, 2.6), (9.5, 5, 9, 2.4), (13, 10, 12, 3.0), (-6.5, 9, 7, 2.0), (7, 11, 8, 2.1), (-17, 13, 13, 3.2), (18, 14, 12, 3.0), (-23, 20, 14, 3.5), (24, 22, 15, 3.7), (-3, 16, 9, 2.4), (2.5, 18, 10, 2.6)))]
    return join(ground(400, 0, (.040, .042, .036), centre=(0, 150)), trees, ridge(150, 60, 420, (.020, .024, .034), 5), ridge(330, 135, 900, (.026, .032, .046), 6), ridge(620, 230, 1700, (.034, .042, .060), 8))


def s03(t, s):
    """The roof flies off, only its lowest row and the black rafters stay; the two run at the lens and past it, one on each side."""
    blown = t - 12.95
    walls = [box((-3, -2, 0), (-.55, -1.9, 2.4), WOOD), box((.55, -2, 0), (3, -1.9, 2.4), WOOD), box((-.55, -2, 2.0), (.55, -1.9, 2.4), WOOD), box((-3, -2, 0), (-2.9, 2, 2.4), WOOD), box((2.9, -2, 0), (3, 2, 2.4), WOOD)]
    lit = 3.2 * np.exp(-(t - 12.5) / .25) + 1.1 * (.8 + .2 * np.sin(23 * t))
    holes = [quad((a, -2.02, .9), (a + .8, -2.02, .9), (a + .8, -2.02, 1.8), (a, -2.02, 1.8), DARK, np.array([1.0, .42, .10]) * lit) for a in (-2.4, 1.6)] + [quad((-.55, -1.95, 0), (.55, -1.95, 0), (.55, -1.95, 2.0), (-.55, -1.95, 2.0), DARK, np.array([1.0, .46, .12]) * lit)]
    roof = []
    for i in range(16):
        for j in range(8):
            for side in (-1, 1):
                k = i * 100 + j * 10 + (side + 1)
                a = np.array([-3.7 + .4625 * i, side * (3.0 - .375 * j), 2.05 + .27 * j])
                tile = np.array([[0, 0, 0], [.45, 0, 0], [.45, -side * .40, .30], [0, -side * .40, .30]])
                age = blown - .05 * np.hypot(a[0] + 1.2, a[1])                      # it breaks from the first hole outwards
                if j > 0 and abs(a[0]) < 3.2 and age > 0:
                    v = np.array([(a[0] + .6) * 1.9, a[1] * 1.7 - 1.5, 7 + 7 * rnd.uniform(4, np.array([k]), 1)[0]])
                    a = a + v * age + np.array([0, 0, -4.9]) * age ** 2
                    if a[2] < -.6:
                        continue
                    ang = age * 9 * (rnd.uniform(4, np.array([k]), 2)[0] - .5)
                    tile = tile @ np.array([[np.cos(ang), 0, np.sin(ang)], [0, 1, 0], [-np.sin(ang), 0, np.cos(ang)]])
                q = a + tile
                roof.append(quad(*q, (.055, .050, .055)))
    for x in (-2.6, -1.3, 0, 1.3, 2.6):                                             # rafters that stay, black in the fire
        roof += [beam((x, side * 2.9, 2.0), (x + .1, side * .15, 4.0 - .5 * (x == 1.3)), .11, DARK) for side in (-1, 1)]
    if blown > 0:                                                                  # and beams that fly
        for k in range(14):
            a, b, c, d = (rnd.uniform(5, np.array([k]), n)[0] for n in range(4))
            p = np.array([-2.4 + 4.8 * a, -1.6 + 3.2 * b, 3.2]) + np.array([(a - .4) * 9, -1.5 - 4 * b, 8 + 6 * c]) * blown + np.array([0, 0, -4.9]) * blown ** 2
            q = np.array([np.cos(7 * d + 6 * blown * (a - .5)), .3, np.sin(7 * d + 6 * blown * (a - .5))]) * (.5 + .6 * c)
            if p[2] > -.3:
                roof.append(beam(p - q, p + q, .11, (.03, .024, .02), np.array([1.0, .32, .06]) * .25))
    run = []
    for t0, path in ((13.25, [(0, -2.1), (-.35, -6.5), (-.45, -13.4)]), (13.65, [(.25, -2.1), (1.7, -6.8), (2.45, -13.4)])):
        if t > t0:
            u = (t - t0) / 2.5 * 2
            i = min(int(u), 1)
            p = np.array(path[i]) + (np.array(path[i + 1]) - np.array(path[i])) * (u - i)
            swing = 40 * np.sin(8.5 * t + 6 * t0)
            run.append(person((*p, .07 * abs(np.sin(8.5 * t))), 0, 1.66, True, DARK, (45 + swing, 45 - swing), lean=14))
    return Scene(join(_hill(), walls, holes, roof, run), smoke=mist(26, (-2.2, 2.2), (-.5, 1.5), (4.5, 14), 1.7, .20 * smooth(12.8, 14.5, t), 7, (.5, 0, .9), t - 12.5))


# ------------------------------------------------------------------------------------------------------------------------------- S04 the brush characters
STROKES = {
    "火": [[(.22, .64), (.31, .47)], [(.80, .68), (.67, .49)], [(.50, .94), (.49, .55), (.38, .28), (.12, .04)], [(.50, .50), (.64, .25), (.92, .05)]],
    "藥": [[(.12, .90), (.46, .90)], [(.32, .98), (.32, .83)], [(.54, .90), (.88, .90)], [(.68, .98), (.68, .83)],
          [(.52, .81), (.46, .74)], [(.38, .73), (.38, .47)], [(.38, .73), (.62, .73), (.62, .47)], [(.38, .60), (.62, .60)], [(.38, .48), (.62, .48)],
          [(.25, .80), (.14, .68), (.27, .67)], [(.27, .67), (.12, .52), (.29, .53)], [(.25, .60), (.32, .49)],
          [(.83, .80), (.72, .68), (.85, .67)], [(.85, .67), (.70, .52), (.88, .53)], [(.83, .60), (.91, .49)],
          [(.07, .37), (.93, .37)], [(.50, .45), (.50, .0)], [(.48, .36), (.30, .16), (.07, .04)], [(.52, .36), (.70, .16), (.93, .04)]]}
PLACE = {"火": (-.15, .06, .30), "藥": (-.165, -.36, .33)}     # x, z of the lower left corner and size


def _ink(t):
    todo = [(c, k, st) for c in "火藥" for k, st in enumerate(STROKES[c])]
    length = [sum(np.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(st, st[1:])) + .25 for _, _, st in todo]
    done = np.clip((t - 16.05) / (17.35 - 16.05), 0, 1) * sum(length)
    out, tip = [], None
    for (c, k, st), ln in zip(todo, length):
        if done <= 0:
            break
        u, (x0, z0, sz) = min(done / ln, 1.0), PLACE[c]
        done -= ln
        pts = np.array(st)
        seg = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
        q = np.linspace(0, seg[-1] * u, 14)
        x, z = np.interp(q, seg, pts[:, 0]) * sz + x0, np.interp(q, seg, pts[:, 1]) * sz + z0
        width = .017 * (1.25 - .8 * (q / seg[-1]) ** 1.5) if c == "火" else .0125 * (1.2 - .7 * (q / seg[-1]) ** 1.5)
        out.append((np.stack([x, 0 * x - .002, z], -1), width, len(out) / len(todo)))
        tip = (x[-1], z[-1])
    return out, tip


@lru_cache(2)
def _next_picture(size):
    """The first picture of S05, just before its first cracker: that is what stands behind the paper."""
    from film import shot

    from .render import frame
    return frame(shot("S05"), 18.4, size, 1).hdr


def s04(t, s):
    ink, tip = _ink(t)
    parts = [quad((-1.6, 0, -1.6), (1.6, 0, -1.6), (1.6, 0, 1.6), (-1.6, 0, 1.6), (.86, .78, .62))]
    for x in np.arange(-1.26, 1.3, .42):                                               # the red ruled columns of a manuscript page carry the wide picture
        parts += [quad((x - w, -.0005, -1.6), (x + w, -.0005, -1.6), (x + w, -.0005, 1.6), (x - w, -.0005, 1.6), (.62, .22, .13)) for w in (.0016,)]
    for p, w, order in ink:
        heat = smooth(17.35 + .32 * order, 17.55 + .32 * order, t)                 # the ink takes fire in the order of the writing
        d = np.gradient(p, axis=0)
        side = np.stack([-d[:, 2], 0 * d[:, 0], d[:, 0]], -1)
        side = side / (np.linalg.norm(side, axis=1, keepdims=True) + 1e-9) * w[:, None]
        a, b = p + side, p - side
        parts.append(Mesh.of(np.concatenate([np.stack([a[:-1], b[:-1], b[1:]], 1), np.stack([a[:-1], b[1:], a[1:]], 1)]), (.012, .010, .012), np.array([1.0, .30, .04]) * 2.2 * heat))
    if tip is not None and t < 17.4:
        parts.append(tube([(tip[0], -.004, tip[1]), (tip[0] + .015, -.05, tip[1] + .05), (tip[0] + .09, -.22, tip[1] + .34)], [.004, .017, .010], (.10, .06, .04), sides=10))
    b = s["burn"]

    def paint(hdr, z, cam, size):
        w, h = size
        f = cam.focal(h)
        X, Y = np.meshgrid((np.arange(w) + .5 - w / 2) / f, (h / 2 - np.arange(h) - .5) / f)
        d = -cam.pos[1] / cam.forward[1]
        x, zz = cam.pos[0] + X * d, cam.pos[2] + Y * d
        from .scene import noise
        n = noise(np.stack([x * 9, zz * 9, 0 * x + 1.0], -1), 3, 4)
        R = b["radius"] * smooth(b["t"], b["t1"], t) ** 1.3
        dist = np.hypot(x - b["centre"][0], zz - b["centre"][1]) - R * (.65 + .7 * n)
        if t > b["t"]:
            char, edge = np.exp(-np.clip(dist, 0, 1) / .035), np.exp(-((dist - .004) / .007) ** 2)
            hdr *= (1 - .93 * char)[..., None]
            hdr[dist < 0] = _next_picture((w, h))[dist < 0] * (.25 + .75 * smooth(17.7, 18.4, t))
            hdr += edge[..., None] * np.array([3.2, .85, .10])
    return Scene(join(parts), None, [Light(np.array([.2, -.5, .5]), np.array([1.0, .75, .45]) * .35, .2)], paint=paint)


# ------------------------------------------------------------------------------------------------------------------------------- S05 string of crackers
@lru_cache(1)
def _alley():
    out = [ground(80, 0, (.10, .095, .09)), quad((-2.1, -30, 0), (-2.1, 12, 0), (-2.1, 12, 4.6), (-2.1, -30, 4.6), (.22, .13, .09)), quad((2.1, -30, 0), (2.1, 12, 0), (2.1, 12, 4.6), (2.1, -30, 4.6), (.22, .13, .09))]
    for y in range(-26, 12, 3):
        for x in (-1.75, 1.75):
            out += [ball((x, y, 2.75), .22, (.30, .03, .02), (1.1, .10, .03), 12, (1, 1, 1.15)), beam((x, y, 3.0), (x, y, 4.5), .02, DARK), box((x * 1.2 - .08, y + 1.2, 0), (x * 1.2 + .08, y + 1.4, 4.4), (.16, .04, .03))]
        out += [box((-2.1, y + 1.2, 3.05), (2.1, y + 1.4, 3.3), (.16, .04, .03)), quad((-.7, y + 1.3, 2.45), (.7, y + 1.3, 2.45), (.7, y + 1.3, 3.05), (-.7, y + 1.3, 3.05), (.20, .05, .03))]
        x = 2.08 if y % 2 else -2.08                                               # a lit door, left and right in turn
        out.append(quad((x, y - .55, .05), (x, y + .55, .05), (x, y + .55, 2.1), (x, y - .55, 2.1), DARK, (1.3, .55, .16)))
    out.append(quad((-2.1, 11, 0), (2.1, 11, 0), (2.1, 11, 6), (-2.1, 11, 6), (.03, .02, .02)))
    return join(out)


def s05(t, s):
    c = s["pyro"][0]
    a, b = np.array(c["pos"]), np.array(c["along"])
    front = np.clip((t - c["t"]) / (c["t1"] - c["t"]), 0, 1)
    left = []
    for k in range(int(front * 130) + 1, 131):
        p = a + (b - a) * k / 130
        turn = k * 2.4
        o = np.array([np.cos(turn), .3, np.sin(turn)]) * .045
        left.append(tube([p, p + o], [.013, .013], (.42, .03, .02), sides=6))
    left.append(beam(a + (b - a) * front, b, .008, (.35, .28, .18)))
    n, i = 420, np.arange(420)
    at = 18.4 + 1.95 * i / n                                                       # shreds of red paper that fly at the lens
    age = t - at
    on = (age > 0) & (age < 1.1)
    if on.any():
        p0 = a + (b - a) * (i[on] / n)[:, None]
        v = rnd.directions(6, i[on]) * 3.4 + np.array([0, -4.5, .8])
        p = p0 + v * (1 - np.exp(-2.4 * age[on]))[:, None] / 2.4 - np.array([0, 0, 1.1]) * (age[on] ** 2)[:, None]
        u, w = rnd.directions(16, i[on]) * .022, rnd.directions(26, i[on]) * .015
        left.append(Mesh.of(np.concatenate([np.stack([p - u - w, p + u - w, p + u + w], 1), np.stack([p - u - w, p + u + w, p - u + w], 1)]), (.60, .045, .03)))
    return Scene(join(_alley(), left), smoke=mist(20, (-.9, 1.2), (-12 + 12 * (1 - front), 1), (.6, 2.3), .5, .10, 8))


# ------------------------------------------------------------------------------------------------------------------------ S06, S07 the hall and the throne
@lru_cache(1)
def _hall():
    out = [ground(140, 0, (.16, .11, .08)), quad((-9, 38, 0), (9, 38, 0), (9, 38, 9), (-9, 38, 9), (.20, .10, .06)), quad((-30, -20, 7.4), (30, -20, 7.4), (30, 45, 7.4), (-30, 45, 7.4), (.07, .035, .025))]
    for y in range(-2, 38, 5):
        out += [pillar((x, y, 0), .34, 7.4, (.30, .045, .03), sides=14) for x in (-4.2, 4.2)]
        out += [ball((x, y + 2.2, 3.5 + .25 * np.sin(y + x)), .30, (.5, .2, .05), np.array([2.2, .90, .22]), 12, (1, 1, 1.2)) for x in (-3.0, -1.0, 1.0, 3.0)]
    out += [box((-1.9, 13.0, .72), (1.9, 14.2, .78), (.20, .07, .04)), quad((-1.9, 12.98, .50), (1.9, 12.98, .50), (1.9, 12.98, .78), (-1.9, 12.98, .78), (.34, .03, .03))]          # the table the rat runs under
    out += [box((x - .05, y - .05, 0), (x + .05, y + .05, .72), (.12, .04, .03)) for x in (-1.8, 1.8) for y in (13.1, 14.1)]
    out += [pillar((x, 13.35 + .3 * (k % 2), .78), .05, .07, (.40, .38, .32), sides=10, top=.09) for k, x in enumerate(np.linspace(-1.5, 1.5, 7))]
    for k in range(3):
        out.append(box((-3.4 + .0 * k, 27.9 + .45 * k, 0), (3.4, 40, .18 * (k + 1)), (.22, .15, .11)))
    return join(out, _throne((0, 32.2, .54)))


def _throne(at):
    x, y, z = at
    gold = (.42, .24, .06)
    return join(box((x - .85, y - .45, z + .34), (x + .85, y + .45, z + .46), gold), box((x - .85, y + .38, z + .46), (x + .85, y + .48, z + 1.55), gold), [box((x + a - .07, y - .45, z), (x + a + .07, y - .30, z + .75), gold) for a in (-.80, .80)],
                [box((x + a - .06, y + .3, z), (x + a + .06, y + .45, z + .4), gold) for a in (-.80, .80)], box((x - .95, y + .40, z + 1.5), (x + .95, y + .50, z + 1.66), gold))


def s06(t, s):
    folk = []
    for k, (x, y) in enumerate([(-.62, 3.4), (.98, 4.6), (-.68, 6.6), (1.25, 7.2), (.45, 8.8), (-1.2, 9.4), (.86, 11.2), (-1.05, 12.0), (1.45, 12.3)]):
        turn = 90 * np.sin(1.7 * t + k * 2)
        folk.append(person((x + .16 * np.sin(2.2 * t + k), y + .10 * np.cos(1.9 * t + 2 * k), .02 + .05 * abs(np.sin(4 * t + k))), turn, 1.62, True, ((.30, .05, .08), (.07, .16, .22), (.34, .20, .05))[k % 3], (75, 60)))
    for k, y in enumerate(range(15, 27, 2)):
        for x in (-1.15, 1.15):
            hop = .18 * max(0.0, np.sin((t - 22.2) * 8 - k)) * (22.2 < t < 24.6)
            folk.append(person((x * (1 + .25 * hop / .18), y, hop), -90 * np.sign(x), 1.75, False, (.05, .05, .07), (15, 15), hat="wide"))
    folk.append(person((0, 32.2, .54), 0, 1.60, True, (.16, .04, .05), (20, 20), sit=True, hat="crown"))
    if 21.9 < t < 22.4:                                                            # a bowl falls off the shaken table
        folk.append(pillar((.62, 14.5 + .5 * (t - 21.9), max(.78 - 4.9 * (t - 21.95) ** 2 * (t > 21.95), 0)), .05, .07, (.42, .40, .34), sides=10, top=.09))
    return Scene(join(_hall(), folk), lights=[Light(np.array([0, y, 3.6]), np.array([1.0, .5, .16]) * 9, 1.4) for y in (2, 10, 18, 26, 33)])


@lru_cache(1)
def _dais():
    screen = [quad((-2.7, 1.75, 0), (2.7, 1.75, 0), (2.7, 1.75, 5.6), (-2.7, 1.75, 5.6), (.40, .26, .11))]
    screen += [box((x - .05, 1.62, 0), (x + .05, 1.74, 5.6), (.20, .09, .04)) for x in (-2.7, -1.35, 1.35, 2.7)] + [box((-2.8, 1.62, 5.5), (2.8, 1.76, 5.75), (.20, .09, .04))]
    return join(ground(30, 0, (.17, .11, .08)), screen, _throne((0, 0, 0)), [pillar((x, .6, 0), .30, 7.5, (.30, .045, .03), sides=16) for x in (-3.5, 3.5)], quad((-15, 4, 0), (15, 4, 0), (15, 4, 9), (-15, 4, 9), (.10, .05, .03)))


def s07(t, s):
    up = smooth(26.3, 27.3, t)
    rise = smooth(26.3, 27.0, t)
    she = person((0, -.05 - .25 * rise, .0), 0, 1.62, True, (.030, .012, .014), (22 + 78 * up, 22 + 78 * up), sit=rise < .35, hat="crown")
    sleeves = []
    if rise >= .35:
        for x in (-1, 1):
            a = np.radians(100 * up)
            hand = np.array([x * (.19 + .52 * np.sin(a)), -.40, 1.40 - .52 * np.cos(a)])
            sleeves.append(Mesh.of([[(x * .2, -.3, 1.36), hand, hand - np.array([x * .10, 0, .72])], [(x * .2, -.3, 1.36), hand - np.array([x * .10, 0, .72]), (x * .18, -.3, .95)]], (.030, .012, .014)))
    shade = []                                                                     # her shadow on the screen, thrown by the fire below
    if t > 25.75:
        body = join(she, sleeves)
        q = body.tri.copy()
        src = np.array([0, -1.6, -.15])
        d = q - src
        w = (1.735 - src[1]) / np.maximum(d[..., 1], .3)
        q = src + d * np.minimum(w, 3.2)[..., None]
        q[..., 1] = 1.735
        shade = [Mesh.of(q, (.035, .018, .010))]
    from film import sample
    return Scene(join(_dais(), she, sleeves, shade), lights=[Light(np.array([x, -1.2, 4.2]), np.array([1.0, .45, .14]) * 1.6 * float(sample([25, 25.4, 28], [1, .35, .35], t)), .6) for x in (-2.6, 2.6)])


# ------------------------------------------------------------------------------------------------------------------------------------- S08 Rome 1481
@lru_cache(1)
def _rome():
    stone, dark = (.30, .24, .18), (.012, .010, .008)
    out = [ground(4000, 0, (.02, .025, .03), water=True), box((-400, -58, -1), (400, 300, 3.5), (.10, .085, .07)), box((-38, -52, 3.5), (52, 44, 17), stone), tube([(7, 0, 17), (7, 0, 38)], [32, 32], stone, sides=48), tube([(7, 0, 38), (7, 0, 41)], [33.5, 33.5], stone, sides=48),
           box((-4, -10, 41), (18, 10, 50), stone), box((1, -5, 50), (13, 5, 54), stone), tube([(7, 0, 54), (7, 0, 57)], [.8, .3], dark, sides=6)]
    for a in np.linspace(0, 2 * np.pi, 40, endpoint=False):
        out.append(box((7 + 33.4 * np.cos(a) - .9, 33.4 * np.sin(a) - .9, 41), (7 + 33.4 * np.cos(a) + .9, 33.4 * np.sin(a) + .9, 43), stone))
    out += [box((x, -52.6, 17), (x + 1.6, -51, 18.8), stone) for x in np.arange(-38, 51, 3.4)]
    out += [pillar((x, -50, 3.5), 7, 19, stone, sides=16) for x in (-38, 52)]
    out += [quad((x, -52.1, 9), (x + 1.2, -52.1, 9), (x + 1.2, -52.1, 11), (x, -52.1, 11), dark, (1.3, .55, .12)) for x in (-24, -10, 6, 20, 34)]
    a, b = np.array([-24.0, -52, 0]), np.array([-96.0, -140, 0])                    # the bridge with five arches, towards the near bank
    d = (b - a) / 5
    side = np.array([d[1], -d[0], 0]) / np.linalg.norm(d) * 5
    for k in range(5):
        p, q = a + d * k, a + d * (k + 1)
        for u0, u1 in zip(np.linspace(0, 1, 13)[:-1], np.linspace(0, 1, 13)[1:]):
            z0, z1 = (8.2 * np.sqrt(max(0, 1 - ((2 * u - 1) / .82) ** 2)) for u in (u0, u1))
            for sgn in (-1, 1):
                e, g = p + (q - p) * u0 + sgn * side, p + (q - p) * u1 + sgn * side
                out.append(quad(e + (0, 0, z0), g + (0, 0, z1), g + (0, 0, 11.5), e + (0, 0, 11.5), stone))
    out.append(quad(a + side + (0, 0, 11.5), b + side + (0, 0, 11.5), b - side + (0, 0, 11.5), a - side + (0, 0, 11.5), stone))
    rng = np.random.default_rng(4)
    for _ in range(70):
        x, y = rng.uniform(-330, 330), rng.uniform(40, 260)
        if abs(x - 7) > 60:
            w, h = rng.uniform(8, 20), rng.uniform(8, 19)
            out += [box((x, y, 3), (x + w, y + 12, 3 + h), (.10, .075, .055)), quad((x + 2, y - .1, 6), (x + 3, y - .1, 6), (x + 3, y - .1, 7.4), (x + 2, y - .1, 7.4), dark, (1.0, .42, .10))]
    return join(out)


@lru_cache(1)
def _romans():
    """People on two low landing stages, left and right of us; between them the water is open, so that the mirror picture of the castle stays free. And one boat."""
    boat = join(box((-9.5, -168, .0), (-3.5, -166.4, .55), (.05, .035, .025)), person((-7, -167, .4), 180, 1.7, False, DARK, (20, 120)), person((-5, -167, .4), 200, 1.66, False, DARK, (15, 20)))
    rng = np.random.default_rng(15)
    folk = [box((-60, -198, -1), (-14.1, -188.5, .3), (.030, .028, .022)), box((-7.9, -198, -1), (60, -188.5, .3), (.030, .028, .022))]
    for k in range(24):
        d = rng.uniform(6.5, 13.5)
        x = -11 + (-1) ** k * rng.uniform(3.4, 6.2)
        folk.append(person((x, -203 + d, .3), 180 + rng.uniform(-22, 22), rng.uniform(1.5, 1.74), k % 3 == 0, DARK, (rng.uniform(8, 20), 150 if k in (3, 8, 13) else rng.uniform(8, 20)), hat=(None, "hood", None, "wide")[k % 4]))
    return join(boat, folk)


def s08(t, s):
    return Scene(join(_rome(), _romans()), smoke=mist(34, (-60, 70), (-20, 25), (44, 95), 15, .11 * smooth(28.6, 30.5, t), 9, (2, 0, 1.5), t - 28))


# ------------------------------------------------------------------------------------------------------------------------------- S09 the engraved prints
@lru_cache(1)
def _prints():
    ink = (.05, .04, .035)
    out = [quad((-1.6, -2.4, -.002), (1.6, -2.4, -.002), (1.6, 2.4, -.002), (-1.6, 2.4, -.002), (.09, .05, .03))]

    def line(p, q, w=.0016):
        p, q = np.array(p, float), np.array(q, float)
        d = q - p
        n = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-9) * w / 2
        out.append(quad((*(p + n), .0012), (*(p - n), .0012), (*(q - n), .0012), (*(q + n), .0012), ink))

    def path(points, w=.0036):
        for p, q in zip(points, points[1:]):
            line(p, q, w)

    def star(x, y, r):
        for a in np.arange(4) * np.pi / 4 + x * 9:
            line((x - r * np.cos(a), y - r * np.sin(a)), (x + r * np.cos(a), y + r * np.sin(a)), .0013)

    for cy in (-.42, .52):
        out.append(quad((-.31, cy - .43, 0), (.31, cy - .43, 0), (.31, cy + .43, 0), (-.31, cy + .43, 0), (.66, .57, .42)))
        for a, b in (((-.28, cy - .40), (.28, cy - .40)), ((-.28, cy + .40), (.28, cy + .40)), ((-.28, cy - .40), (-.28, cy + .40)), ((.28, cy - .40), (.28, cy + .40))):
            line(a, b, .003)
        for y in np.arange(cy + .13, cy + .39, .011):                               # the sky is drawn with level strokes, open where the sun stands
            gap = np.sqrt(max(0, .085 ** 2 - (y - cy - .195) ** 2)) if cy > 0 else 0
            for p, q in ((-.27, -gap), (gap, .27)):
                line((p, y), (q, y), .0008)
    cy = -.42                                                                       # Rome: base, round drum, tower, bridge, river, and the fan of rockets
    path([(-.19, cy - .21), (-.19, cy - .10), (.19, cy - .10), (.19, cy - .21), (-.19, cy - .21)])
    path([(-.12, cy - .10), (-.12, cy + .02), (.12, cy + .02), (.12, cy - .10)])
    path([(-.13, cy + .02), (.13, cy + .02), (.13, cy + .035), (-.13, cy + .035), (-.13, cy + .02)], .0028)
    path([(-.035, cy + .035), (-.035, cy + .075), (.035, cy + .075), (.035, cy + .035)], .0028)
    for x in np.arange(-.12, .121, .02):
        line((x, cy + .035), (x, cy + .045), .007)
    for x in np.arange(-.114, .115, .0085):                                         # the drum turns away at its sides: closer strokes there
        line((.119 * np.sin(x / .115 * 1.45), cy - .10), (.119 * np.sin(x / .115 * 1.45), cy + .02), .0013)
    for x in np.arange(-.185, .186, .011):
        line((x, cy - .21), (x, cy - .10), .0012)
    for x in (-.13, -.065, 0, .065, .13):
        line((x, cy - .165), (x, cy - .135), .010)
    for k in range(3):                                                              # three arches of the bridge
        a = np.linspace(0, np.pi, 11)
        path([(-.262 + .044 * k + .017 * np.cos(q), cy - .235 + .024 * np.sin(q)) for q in a], .0026)
    path([(-.28, cy - .20), (-.15, cy - .205)], .0036)
    for y in np.arange(cy - .38, cy - .245, .012):
        line((-.26, y), (.26, y), .0011)
    for a in np.linspace(-65, 65, 27):
        r = np.radians(a)
        far = (.33 * np.sin(r) * .8, cy + .05 + .30 * np.cos(r))
        line((.10 * np.sin(r), cy + .05), far, .0022)
        star(*far, .010)
    cy = .52                                                                        # London 1749: the wooden palace, 125 m wide and 35 m high, a sun above its middle
    for x0, x1, top in ((-.25, -.185, .035), (.185, .25, .035), (-.185, -.095, -.005), (.095, .185, -.005), (-.095, .095, .055)):
        path([(x0, cy - .12), (x0, cy + top), (x1, cy + top), (x1, cy - .12)])
        line((x0, cy + top - .014), (x1, cy + top - .014), .0018)
        for x in np.arange(x0 + .012, x1 - .004, .0155):                            # pairs of columns
            for d in (0, .005):
                line((x + d, cy - .10), (x + d, cy + top - .016), .0020)
    path([(-.105, cy + .055), (0, cy + .098), (.105, cy + .055)], .0036)
    path([(-.25, cy - .12), (.25, cy - .12)], .005)
    path([(-.25, cy - .10), (.25, cy - .10)], .002)
    a = np.linspace(0, 2 * np.pi, 33)
    path([(.034 * np.cos(q), cy + .195 + .034 * np.sin(q)) for q in a], .0034)
    path([(.026 * np.cos(q), cy + .195 + .026 * np.sin(q)) for q in a], .0014)
    for k, q in enumerate(a[:-1]):
        r = .078 if k % 2 == 0 else .060
        line((.040 * np.cos(q), cy + .195 + .040 * np.sin(q)), (r * np.cos(q), cy + .195 + r * np.sin(q)), .0026)
    for y in np.arange(cy - .38, cy - .135, .014):
        line((-.26, y), (.26, y), .0011)
    for x in (-.225, -.185, -.145, .145, .185, .225):
        far = (x * 1.13, cy + .345 - abs(x) * .3)
        line((x, cy + .04), far, .0022)
        star(*far, .016)
    return join(out, tube([(.48, .15, 0), (.48, .15, .16)], [.022, .020], (.7, .62, .45), sides=14))


def s09(t, s):
    lights = [Light(np.array([.48, .15, .21]), np.array([1.0, .55, .20]) * .10 * (1 + .1 * np.sin(17 * t)), .03)]
    burnt = []
    if t > 34.6:                                                                    # the right wing, from its outer corner inwards
        r = .02 + .085 * (t - 34.6) ** .8
        c = np.array([.238, .452, .0022])
        a = np.linspace(0, 2 * np.pi, 40)
        ring = np.stack([c[0] + r * np.cos(a) * (1 + .15 * np.sin(5 * a)), c[1] + r * np.sin(a) * (1 + .15 * np.cos(4 * a)), 0 * a + c[2]], -1)
        burnt = [Mesh.of([[c, p, q] for p, q in zip(ring, ring[1:])], (.012, .010, .010)), Mesh.of([[p, q, q * [1, 1, 1] + (q - c) * .07] for p, q in zip(ring, ring[1:])], (.02, .01, .01), (3.0, .75, .08))]
    return Scene(join(_prints(), burnt), dots([(.48, .15, .20)], np.array([1.0, .55, .18]) * .05, .012), lights)


# ------------------------------------------------------------------------------------------------------------------------ S10 only the colour of fire, S11
@lru_cache(1)
def _bank():
    rng = np.random.default_rng(12)
    far = [box((x, -30 + rng.uniform(0, 40), 0), (x + rng.uniform(8, 18), 20, rng.uniform(5, 14)), (.05, .045, .045)) for x in np.arange(-260, 260, 17)]
    return join(ground(6000, 0, (.02, .025, .03), water=True), box((-600, -262 - 40, -1), (600, -222, .02), (.05, .055, .035)), box((-900, -42, -1), (900, 900, 1.5), (.05, .05, .045)), far, ridge(500, 70, 2200, (.02, .022, .03), 9))


WEAR = ((("wide", True), (None, True), ("hood", True)), (("hood", True), (None, True), ("bonnet", True)), (("tricorn", False), ("bonnet", True), ("tricorn", False)), (("top", False), ("bonnet", True), ("top", False)))


@lru_cache(4)
def _people_of(era):
    """The same places on the bank, other clothes: 1110, about 1500, about 1750, 1830."""
    rng = np.random.default_rng(5)
    folk = []
    for k, (x, y, h) in enumerate(((-2.35, -256.4, 1.70), (-1.45, -257.6, 1.62), (-.55, -255.2, 1.74), (.75, -255.0, 1.66), (1.55, -257.3, 1.72), (2.5, -256.0, 1.60))):
        hat, robe = WEAR[era][k % 3]
        folk.append(person((x, y, .02), 180 + rng.uniform(-20, 20), h, robe, DARK, (12, 150 if (k + era) % 6 == 4 else 14), hat=hat))
    for k in range(46):
        hat, robe = WEAR[era][k % 3]
        folk.append(person((rng.uniform(-19, 19), rng.uniform(-252, -232), .02), 180 + rng.uniform(-25, 25), rng.uniform(1.5, 1.8), robe, DARK, (rng.uniform(8, 20), rng.uniform(8, 20) if k % 7 else 140), hat=hat))
    return join(folk)


def s10(t, s):
    """Every flash of a new burst shows the same bank a few hundred years later."""
    return Scene(join(_bank(), _people_of(sum(t >= x for x in s["crowds"]))))


@lru_cache(1)
def _burner():
    z = [-.088, -.086, -.074, -.056, -.036, -.020, -.010, -.007, .004]
    r = [.046, .056, .061, .058, .040, .020, .014, .017, .015]
    return join(tube([(0, 0, h) for h in z], r, (.42, .27, .10), sides=40), pillar((0, 0, .004), .0042, .010, (.10, .09, .08), sides=10), box((-.9, -.5, -.10), (.9, .9, -.088), (.055, .042, .034)))


@lru_cache(1)
def _jars():
    """The laboratory left and right of the flame: jars, flasks and a wall that take every colour of it."""
    out = [quad((-1.2, .62, -.1), (1.2, .62, -.1), (1.2, .62, .9), (-1.2, .62, .9), (.10, .085, .07)), box((-1.2, .34, .098), (-.13, .52, .108), (.09, .06, .04)), box((.13, .34, .098), (1.2, .52, .108), (.09, .06, .04))]
    rng = np.random.default_rng(83)
    glass = ((.34, .40, .40), (.42, .36, .26), (.26, .36, .42), (.40, .40, .38))
    for z, y in ((-.088, .22), (.108, .43)):
        for sgn in (-1, 1):
            x = .125 if z < 0 else .17
            while x < .85:
                r, h = rng.uniform(.020, .036), rng.uniform(.06, .125)
                x += r
                c = glass[rng.integers(4)]
                at = (sgn * x, y + rng.uniform(-.03, .03))
                out.append(tube([(*at, z + v * h) for v in (0, .02, .62, .74, .80, .97, 1.0)], [r * k for k in (.9, 1, 1, .62, .36, .36, .46)], c, sides=18))
                out.append(tube([(*at, z + v * h) for v in (.05, .12, .13 + .3 * rng.uniform())], [r * 1.004] * 3, [(.62, .58, .52), (.45, .12, .08), (.16, .30, .20), (.18, .22, .42)][rng.integers(4)], sides=18))
                x += r + rng.uniform(.008, .03)
    return join(out)


def s11(t, s):
    """A brass burner. A glass spatula with a pinch of salt comes into the flame for each metal."""
    away = min(smooth(0, .30, abs(t - hit)) for hit in (43.0, 43.75, 44.5)) if t < 44.5 else 0
    tip = np.array([.010 + .075 * away, -.004, .050 + .020 * away])
    spatula = [tube([tip, tip + (.05, .004, .016), tip + (.30, .02, .09)], [.0042, .0016, .0022], (.42, .46, .47), sides=8), ball(tip + (0, 0, .002), .0036, (.80, .80, .78), detail=8, squash=(1.3, 1, .7))]
    return Scene(join(_burner(), _jars(), spatula if t > 42.4 else []))
