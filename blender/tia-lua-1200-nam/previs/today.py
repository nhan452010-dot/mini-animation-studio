"""Storyboard sets of today: S12 to S21."""
from functools import lru_cache

import numpy as np

from film import Puffs, Segments, camera_at, path_at

from .scene import Light, Scene, colour, dots, join, lines, rnd, smooth
from .shapes import Mesh, ball, beam, box, crowd, ground, person, pillar, quad, ridge, tube

DARK, LANTERN = (.018, .016, .018), np.array([1.0, .46, .13])


# --------------------------------------------------------------------------------------------------------------------- S12 colours, from inside the crowd
@lru_cache(1)
def _around():
    folk = [person((x, y, 0), turn, h, False, DARK, arms) for x, y, turn, h, arms in
            ((-1.05, 1.0, 170, 1.72, (15, 15)), (1.15, 1.25, 190, 1.78, (15, 20)), (-2.0, 2.6, 180, 1.70, (150, 40)), (.35, 2.9, 175, 1.62, (15, 15)), (1.9, 3.2, 185, 1.74, (30, 165)), (-.8, 4.1, 180, 1.8, (12, 12)), (-3.2, 4.6, 180, 1.7, (15, 15)), (3.4, 5.0, 180, 1.75, (15, 15)))]
    kid = person((-2.55, 1.9, 1.38), 180, .95, False, DARK, (110, 95), sit=True)
    return join(ground(900, 0, (.05, .05, .045)), folk, kid, person((-2.55, 1.95, 0), 180, 1.76, False, DARK, (60, 60)))


def s12(t, s):
    return Scene(_around())


# --------------------------------------------------------------------------------------------------------------------------------- S13 the giant shell
def _shell_ball(at, turn=0.0, r=.6):
    m = ball((0, 0, 0), r, (.50, .36, .20), detail=30)
    c = m.tri.mean(1)
    band = (np.abs(np.modf((np.arctan2(c[:, 1], c[:, 0]) / np.pi * 6) % 1)[0] - .5) > .46) | (np.abs(np.abs(c[:, 2]) / r - .35) < .03)
    m.albedo[band] = (.22, .13, .07)
    m.albedo[np.abs(c[:, 2]) > r * .93] = (.10, .07, .05)
    return m.moved(at, turn)


BORE, COLLAR, RIM = .63, .86, .30                                                     # the mortar stands in the ground: only its rim looks out


def _pit(hole, size, z, tint, sides=48):
    """Flat ground with a round hole."""
    a, r = np.linspace(0, 2 * np.pi, sides + 1), (hole, hole + .5, 6, 60, size)
    at = lambda k, q: (r[k] * np.cos(q), r[k] * np.sin(q), z)
    return [quad(at(k, p), at(k + 1, p), at(k + 1, q), at(k, q), tint) for p, q in zip(a, a[1:]) for k in range(len(r) - 1)]


def _mortar():
    """Rim, bore and a ring of sandbags; the rim is at height RIM."""
    rng = np.random.default_rng(9)
    steel, a = (.17, .18, .20), np.linspace(0, 2 * np.pi, 49)
    top = [quad((BORE * np.cos(p), BORE * np.sin(p), RIM), (COLLAR * np.cos(p), COLLAR * np.sin(p), RIM), (COLLAR * np.cos(q), COLLAR * np.sin(q), RIM), (BORE * np.cos(q), BORE * np.sin(q), RIM), steel) for p, q in zip(a, a[1:])]
    bolts = [pillar((.71 * np.cos(p), .71 * np.sin(p), RIM), .030, .04, (.26, .27, .29), sides=6) for p in np.linspace(0, 2 * np.pi, 16, endpoint=False)]
    bags = [ball((0, 0, .11), .26, (.20, .165, .11), detail=10, squash=(.75, 1.35, .5)).moved((1.13 * np.cos(p), 1.13 * np.sin(p), 0), np.degrees(p)) for p in np.linspace(0, 2 * np.pi, 10, endpoint=False) + rng.uniform(-.05, .05, 10)]
    bore = [tube([(0, 0, RIM), (0, 0, RIM - .5), (0, 0, RIM - 5)], [BORE] * 3, (.05, .05, .055), sides=48, caps=False), pillar((0, 0, RIM - 5.1), .7, .05, (.01, .01, .01))]
    return join(top, bolts, bags, bore, tube([(0, 0, -.2), (0, 0, RIM)], [COLLAR] * 2, steel, sides=48, caps=False))


@lru_cache(1)
def _valley():
    rng = np.random.default_rng(6)
    base = (.030, .034, .030)
    hills = [ridge(900, 180, 3000, (.030, .034, .050), 11), ridge(1700, 330, 5200, (.050, .046, .070), 12), ridge(3200, 620, 9000, (.090, .070, .100), 14)]
    homes = []
    for _ in range(260):
        x, y = rng.uniform(-420, 420), rng.uniform(90, 820)
        homes.append(ball((x, y, 2.2), .9, DARK, LANTERN * rng.uniform(.5, 2.2), 6))
    truck = [box((6.4, 4.6, .5), (9.4, 6.6, 2.3), DARK), beam((7.6, 5.4, 2.0), (.12, .12, 11.0), .30, (.05, .05, .05)), beam((7.9, 5.9, 3.0), (.12, .12, 11.0), .12, (.05, .05, .05))]
    return join(_pit(COLLAR - .02, 6000, 0, base), hills, homes, truck, _mortar())


def s13(t, s):
    z = path_at(s["body"], t)[2]
    sway = .03 * np.sin(1.9 * t) * smooth(RIM, 1.6, z)                                # no room for swinging inside
    shell = _shell_ball((sway, 0, z), 14 * np.sin(.9 * t))
    hook = np.array([sway * .8, .02, z + 1.55])
    rope = [beam(hook, (.12, .12, 11.0), .03, (.30, .26, .20)), box(hook - (.07, .07, 0), hook + (.07, .07, .26), (.40, .26, .06)), [beam((sway + a, b, z + .46), hook, .018, (.30, .26, .20)) for a, b in ((-.38, 0), (.38, 0), (0, .38), (0, -.38))]]
    reach = 20 + 108 * smooth(48.9, 49.5, t) - 42 * smooth(49.5, 50.4, t) - 48 * smooth(51.4, 52.4, t)     # their hands meet the ball, lead it over the rim and let it go
    crew = [person((-1.42, -.12, 0), 172, 1.70, False, DARK, (reach, 18), hat="helmet"), person((1.42, .05, 0), 188, 1.74, False, DARK, (15, reach + 3), hat="helmet"),
            person((-1.0, 1.75, 0), 8, 1.68, False, DARK, (25, 50), hat="helmet"), person((2.05, -1.7, 0), 200, 1.66, False, DARK, (158 + 8 * np.sin(5 * t), 15), hat="helmet")]
    tag = np.array([sway + .10, -.66, z - .10])                                      # the paper with the sender's words, never readable
    a = .5 * np.sin(2.3 * t)
    w = np.array([np.cos(a), np.sin(a), 0]) * .10
    paper = [quad(tag - w, tag + w, tag + w - (0, 0, .42), tag - w - (0, 0, .42), (.86, .84, .78)), quad(tag - w * .12 - (0, .004, .05), tag + w * .12 - (0, .004, .05), tag + w * .12 - (0, .004, .36), tag - w * .12 - (0, .004, .36), (.12, .10, .10))] if z > .95 else []
    lamp = Light(np.array([-2.5, -1.9, 2.5]), LANTERN * 7.5, .15)
    hung = join(ball(lamp.pos, .15, (.4, .2, .1), LANTERN * 1.7, 12, (1, 1, 1.25)), beam(lamp.pos - (0, 0, 2.5), lamp.pos + (0, 0, .5), .04, DARK))
    return Scene(join(_valley(), rope, crew, shell, paper, hung), lights=[lamp])


# --------------------------------------------------------------------------------------------------------------------------------------- S14 two lanterns
@lru_cache(1)
def _grass():
    rng = np.random.default_rng(3)
    blade = []
    for _ in range(2600):
        x, y = rng.uniform(-1.9, 1.9), rng.uniform(-.9, 2.6)
        if min(np.hypot(x + .55, y), np.hypot(x - .70, y - .1), np.hypot(x + .80, y + .10), np.hypot(x - .40, y + .06)) < .15:
            continue
        h, a, r = rng.uniform(.05, .15), rng.uniform(0, 6.28), .004
        blade.append([(x - r, y, 0), (x + r, y, 0), (x + .4 * h * np.cos(a), y + .4 * h * np.sin(a), h)])
    wool = (.62, .34, .30)                                                           # for the one who came: a pair of knitted shoes, as long as a finger
    shoes = [join(ball((0, -.018, .020), .026, wool, detail=12, squash=(.78, 1.6, .75)), tube([(0, .012, .025), (0, .012, .056)], [.020, .022], wool, sides=12, caps=False)).moved((x, -.10, 0), a) for x, a in ((-.835, 14), (-.775, -10))]
    straw = (.46, .36, .19)                                                          # for the one who left: a straw hat, worn thin
    hat = [tube([(.40, -.06, .012), (.40, -.06, .020)], [.150, .150], straw, sides=28), tube([(.40, -.06, .018), (.40, -.06, .075), (.40, -.06, .092)], [.085, .076, .040], straw, sides=20), tube([(.40, -.06, .020), (.40, -.06, .036)], [.087, .086], (.10, .05, .03), sides=20, caps=False)]
    return join(ground(60, 0, (.040, .046, .030)), Mesh.of(blade, (.065, .085, .040)), shoes, hat, [person((x, y, 0), a, h, False, DARK, arms, sit=si) for x, y, a, h, arms, si in
                ((-1.35, 4.2, 180, 1.74, (15, 35), False), (-.95, 4.25, 175, 1.62, (45, 45), False), (1.45, 5.4, 180, 1.60, (10, 10), True))],
                box((1.0, 5.45, .30), (1.95, 5.9, .42), (.05, .04, .03)), ball((-.98, 4.02, 1.16), .12, (.30, .28, .26), detail=8, squash=(1.5, 1, 1)))


def _lamp(at, on, r=.135, h=.36):
    x, y, z = at
    g = LANTERN * on
    return join(tube([(x, y, z + .02), (x, y, z + .10), (x, y, z + h - .08), (x, y, z + h)], [r * .72, r, r, r * .72], (.50, .40, .28), g * .9, 24, caps=False), pillar((x, y, z), r * .75, .02, DARK, sides=24), pillar((x, y, z + h), r * .75, .02, DARK, sides=24))


def s14(t, s):
    a = 1.9 * smooth(53.2, 53.7, t) * (1 + .05 * np.sin(13 * t))
    b = (.95 - .72 * smooth(55.4, 57.0, t)) * (1 + .09 * np.sin(11 * t) * np.sin(4.1 * t))
    lamps = [Light(np.array([-.55, 0, .20]), LANTERN * .42 * a, .13), Light(np.array([.70, .1, .20]), LANTERN * .42 * b, .13)]
    i = np.arange(150)
    p = np.stack([-9 + 18 * rnd.uniform(7, i, 1), 9 + 14 * rnd.uniform(7, i, 2), .3 + 1.2 * rnd.uniform(7, i, 3)], -1)
    tip = path_at([k for k in s["spark"] if k["t"] < 53.4], t) + np.array([-.55, -.45, .62]) * smooth(53.30, 53.85, t)          # a hand with a taper lights the first one and leaves
    palm = tip + np.array([-.075, -.055, .105])
    hand = [beam(tip, palm, .004, (.45, .38, .25)), ball(palm, .036, (.36, .20, .13), detail=10, squash=(.8, 1.1, .9)), tube([palm, palm + (-.16, -.17, .16), palm + (-.60, -.62, .55)], [.022, .034, .05], (.10, .08, .09), sides=10)] if t < 53.9 else []
    return Scene(join(_grass(), _lamp((-.55, 0, 0), a), _lamp((.70, .1, 0), b), hand), dots(p, LANTERN * .10, .05), lamps)


# ------------------------------------------------------------------------------------------------------------------------------------ S15 the mouth
@lru_cache(1)
def _mouth():
    """The mortar of S13, moved so that its rim is at height 0. The fuse lies on the steel round the mouth like the hand of a clock."""
    c = np.linspace(-np.pi / 2, -2.5 * np.pi, 60)
    fuse = [beam((.8 * np.cos(p), .8 * np.sin(p), RIM), (.8 * np.cos(q), .8 * np.sin(q), RIM), .018, (.30, .24, .15)) for p, q in zip(c, c[1:])]
    return join(_pit(COLLAR - .02, 60, 0, (.10, .085, .065)), _mortar(), fuse).moved((0, 0, -RIM))


def s15(t, s):
    parts = [_mouth()]
    age = t - 59.72                                                                  # the shell comes out of the mouth and covers the lens
    if age > 0:
        parts.append(_shell_ball((0, 0, -1.5 + 17.5 * age), 200 * age))
    beat = sum(np.exp(-((t - b - d) / .05) ** 2) * k for b in s["beats"] for d, k in ((0, 1.0), (.22, .6)))
    fire = np.exp(-((t - 59.84) / .07) ** 2)                                          # the burning gas that came out first lights it from the front
    return Scene(join(parts), lights=[Light(np.array([-3.2, -2.2, 2.6]), LANTERN * (1.3 + .9 * beat), .4), Light(np.array([3.0, 2.6, 3.0]), np.array([.5, .62, 1.0]) * .9, .5), Light(np.array([.9, -1.3, 3.2]), LANTERN * 9 * fire, .3)])


# ---------------------------------------------------------------------------------------------------------------------------------------- S16 the climb
@lru_cache(1)
def _below():
    rng = np.random.default_rng(21)
    lamps, river = [], []
    x = np.linspace(-3000, 3000, 60)
    y = 240 + 150 * np.sin(x / 420) + 60 * np.sin(x / 170 + 1)
    for a, b, c, d in zip(x, y, x[1:], y[1:]):
        river.append(quad((a, b - 34, .4), (c, d - 34, .4), (c, d + 34, .4), (a, b + 34, .4), (.05, .06, .09), (.006, .008, .014)))
    for _ in range(900):
        r, a = 60 + 900 * rng.uniform() ** .8, rng.uniform(0, 6.28)
        p = np.array([r * np.cos(a), r * np.sin(a) + 90, 3])
        s = rng.uniform(1.0, 2.6)
        lamps.append([(p[0] - s, p[1] - s, 3), (p[0] + s, p[1] - s, 3), (p[0], p[1] + s, 3)])
    m = Mesh.of(lamps, DARK, LANTERN)
    m.glow *= rng.uniform(.6, 3.0, (len(m.tri), 1))
    return join(ground(16000, 0, (.030, .036, .034)), river, m, ridge(1500, 330, 6000, (.040, .042, .060), 31), ridge(-1400, 300, 6000, (.040, .042, .060), 32), ridge(2900, 620, 11000, (.060, .060, .085), 33))


@lru_cache(1)
def _cloud_sea():
    """The top of the cloud layer in the light of the moon, seen after the shell has come through."""
    x, y = np.meshgrid(np.linspace(-1, 1, 90), np.linspace(-1, 1, 90), indexing="ij")
    x, y = 4200 * np.sign(x) * np.abs(x) ** 2.2, 4200 * np.sign(y) * np.abs(y) ** 2.2   # finer near the middle
    z = 446 + 9 * np.sin(x / 61 + 1.3 * np.sin(y / 83)) * np.cos(y / 57) + 14 * np.sin(x / 210 + 2) * np.sin(y / 260 + .7 * np.sin(x / 300))
    p = np.stack([x, y, z], -1)
    return Mesh.of(np.concatenate([np.stack([p[:-1, :-1], p[1:, :-1], p[1:, 1:]], 2).reshape(-1, 3, 3), np.stack([p[:-1, :-1], p[1:, 1:], p[:-1, 1:]], 2).reshape(-1, 3, 3)]), (.50, .52, .58))


def s16(t, s):
    p, cam = path_at(s["body"], t), camera_at(s, t)
    turn = 40 * (t - 60) * (1 - smooth(62.6, 63.6, t)) + 40 * 3.1 * smooth(62.6, 63.6, t)
    lit = Light(p + np.array([.30, -.62, -.50]), LANTERN * .30 * (1 - smooth(64.2, 64.5, t)), .1)
    i = np.arange(60)
    a = 6.28 * rnd.uniform(3, i, 1)
    r = 6 + 60 * rnd.uniform(3, i, 2)
    cloud = Puffs(np.stack([r * np.cos(a), r * np.sin(a), 455 + 22 * rnd.uniform(3, i, 3)], -1), 11 + 10 * rnd.uniform(3, i, 4), np.full(60, .55), i * 1.0)
    k = np.arange(72)                                                                # embers that hang in the air beside it: nothing weighs anything up here
    d = rnd.sphere(72, 5) * (.85 + 1.9 * rnd.uniform(5, k, 7) ** 1.5)[:, None]
    glow = smooth(62.4, 63.2, t) * (1 - smooth(63.7, 64.35, t - .25 * rnd.uniform(5, k, 8)))
    seg = [dots(p + d + np.array([0, 0, -.35]) * (t - 63.2) + .05 * np.sin(1.3 * t + 6.28 * rnd.uniform(5, k, 9))[:, None], LANTERN * (.0011 * glow * (.3 + rnd.uniform(5, k, 6)))[:, None], .006)]
    way = p - cam.pos                                                                # the moon stands right behind the ball: a thin silver ring
    way = way / np.linalg.norm(way)
    e1 = np.cross(way, [0, 0, 1.0])
    e1 /= np.linalg.norm(e1)
    q = np.linspace(0, 2 * np.pi, 97)
    ring = p - way * .05 + .603 * (np.cos(q)[:, None] * e1 + np.sin(q)[:, None] * np.cross(e1, way))
    seg.append(lines(ring[None], (np.array([.80, .90, 1.10]) * .0055 * smooth(62.9, 63.5, t))[None, None], .006))
    return Scene(join(_below(), _shell_ball(p, turn), _cloud_sea() if cam.pos[2] > 468 else []), Segments.join(seg), [lit], smoke=cloud)


# ------------------------------------------------------------------------------------------------------------------------------- S17, S18 the great bloom
@lru_cache(1)
def _far_valley():
    rng = np.random.default_rng(41)
    out = [ground(30000, -1.0, (.10, .12, .085)), quad((-2600, -1250, 0), (2600, -1250, 0), (2600, -760, 0), (-2600, -760, 0), (.02, .025, .03), water=True)]
    out += [ridge(1500, 330, 8000, (.075, .090, .070), 42), ridge(3400, 700, 15000, (.075, .085, .085), 43), ridge(-1500, 45, 6000, (.040, .046, .036), 44, base=-6, n=140)]
    homes = []
    for _ in range(420):
        x, y = rng.uniform(-900, 900), rng.uniform(-740, 900)
        w, h = rng.uniform(7, 13), rng.uniform(4, 8)
        homes.append(box((x, y, -1), (x + w, y + w * .8, h), (.16, .14, .12)))
        homes.append(quad((x + 2, y - .2, 1.5), (x + 4, y - .2, 1.5), (x + 4, y - .2, 3.2), (x + 2, y - .2, 3.2), DARK, LANTERN * rng.uniform(.6, 2)))
    return join(out, homes)


def s17(t, s):
    return Scene(_far_valley())


@lru_cache(1)
def _bankside():
    rng = np.random.default_rng(51)
    blade = []
    for _ in range(9000):
        y = -299.2 + 26 * rng.uniform() ** 1.8
        half = 1.0 + (y + 300) * .8
        x = rng.uniform(-half, half)
        blade.append((x, y, rng.uniform(.16, .42), rng.uniform(-.5, .5)))
    folk = join(crowd(46, (-17, 17), (-290.5, -274), 0, 52, turn=180, up=.05), [person((x, y, 0), 180, h, False, DARK, a) for x, y, h, a in ((-1.55, -296.2, 1.74, (15, 15)), (-1.02, -296.0, 1.62, (15, 60)), (1.45, -295.4, 1.70, (15, 15)))])
    return np.array(blade), folk, join(ground(9000, 0, (.05, .055, .036)), quad((-4000, -262, .02), (4000, -262, .02), (4000, -60, .02), (-4000, -60, .02), (.02, .025, .03), water=True), ridge(700, 150, 4000, (.035, .040, .040), 53))


def s18(t, s):
    b, folk, land = _bankside()
    hit = smooth(67.0, 67.12, t) * np.exp(-max(t - 67.1, 0) / .8)                    # the shock wave: everything leans away and springs back
    bend = 1.25 * hit * np.cos(3.2 * max(t - 67.05, 0)) + .10 * np.sin(1.3 * t + b[:, 0])
    x, y, h, lean = b.T
    tip = np.stack([x + h * (.25 * lean), y - h * np.sin(bend), h * np.cos(bend) * (1 - .25 * hit)], -1)
    grass = Mesh.of(np.stack([np.stack([x - .009, y, 0 * x], -1), np.stack([x + .009, y, 0 * x], -1), tip], 1), (.07, .085, .04))
    lamps, hung = [], []
    for k, (lx, ly) in enumerate([(-3.4, -291), (3.6, -292), (-7.5, -285), (8.2, -284), (0.2, -279)]):
        swing = (.9 * hit * np.cos(5.2 * max(t - 67.05, 0)) + .05 * np.sin(1.7 * t + k))
        top = np.array([lx, ly, 3.1])
        p = top + .55 * np.array([.35 * np.sin(swing), -np.sin(swing), -np.cos(swing)])
        hung.append(join(beam((lx, ly + .15, 0), (lx, ly + .15, 3.2), .06, DARK), beam((lx, ly + .15, 3.15), top, .04, DARK), beam(top, p, .012, DARK), ball(p, .19, (.4, .2, .1), LANTERN * 1.5, 12, (1, 1, 1.2))))
        lamps.append(Light(p, LANTERN * .05, .2))
    ducked = Mesh(folk.tri * (1, 1, 1 - .15 * hit), folk.albedo, folk.glow, folk.water, folk.normal)      # everybody ducks for a moment
    return Scene(join(land, ducked, grass, hung), lights=lamps)


# ---------------------------------------------------------------------------------------------------------------------------- S19 the computer lights them
def s19(t, s):
    seg, parts = [], [quad((-.6, .002, -.7), (.6, .002, -.7), (.6, .002, .7), (-.6, .002, .7), (0, 0, 0), (.004, .006, .010))]
    cols, rows = 13, 18
    order = np.arange(cols * rows)
    x, z = (order % cols - (cols - 1) / 2) * .0195, -.028 - (order // cols) * .0150
    fired = (order + 9 * rnd.uniform(1, order, 1)) / (cols * rows) < (t - 72.0) / 1.45
    age = (t - 72.0) - (order + 9 * rnd.uniform(1, order, 1)) / (cols * rows) * 1.45
    pal = np.array([colour(c) for c in ("red", "gold", "green", "teal", "blue", "violet")])[(order // cols) // 3]
    for k in order:
        g = pal[k] * (.9 + 5 * np.exp(-max(age[k], 0) / .06)) if fired[k] else np.array([.035, .045, .06])
        parts.append(quad((x[k] - .0070, 0, z[k] - .0050), (x[k] + .0070, 0, z[k] - .0050), (x[k] + .0070, 0, z[k] + .0050), (x[k] - .0070, 0, z[k] + .0050), (0, 0, 0), g))
    n = max(0, 3 - int((t - 72.0) / .5))                                              # 3, 2, 1 as seven bars each
    bars = {3: "abgcd", 2: "abged", 1: "bc", 0: "abcdef"}[n]
    X, Z, W, H, T = 0.0, .085, .044, .048, .010
    box7 = {"a": (X, Z + H, W, T), "d": (X, Z - H, W, T), "g": (X, Z, W, T), "b": (X + W, Z + H / 2, T, H * .92), "c": (X + W, Z - H / 2, T, H * .92), "f": (X - W, Z + H / 2, T, H * .92), "e": (X - W, Z - H / 2, T, H * .92)}
    hot = .8 + 2.6 * np.exp(-((t - 72.0) % .5) / .10)
    for b in bars:
        cx, cz, w, h = box7[b]
        w, h = (w * .82, h) if b in "adg" else (w, h * .5)
        parts.append(quad((cx - w, 0, cz - h), (cx + w, 0, cz - h), (cx + w, 0, cz + h), (cx - w, 0, cz + h), (0, 0, 0), np.array([1.0, .82, .60]) * hot))
    near = np.array([.046, -.021 - .004 * np.sin(2.1 * t), -.072])                    # a finger over the glass; it does not press, the machine does it alone
    parts += [tube([near, near + (.012, -.022, -.020), near + (.024, -.050, -.046), near + (.040, -.085, -.080)], [.0062, .0078, .0084, .0100], (.42, .27, .20), sides=12),
              ball(near + np.array([.048, -.105, -.108]), .040, (.38, .24, .18), detail=14, squash=(.75, 1.0, .9)), tube([near + (.05, -.11, -.12), near + (.10, -.20, -.26)], [.030, .038], (.05, .05, .06), sides=12)]
    u = (t - 72.0) / 1.5
    parts += [quad((-.124, 0, -.006), (.124, 0, -.006), (.124, 0, -.003), (-.124, 0, -.003), (0, 0, 0), (.05, .06, .08)), quad((-.124, -.001, -.007), (-.124 + .248 * u, -.001, -.007), (-.124 + .248 * u, -.001, -.002), (-.124, -.001, -.002), (0, 0, 0), (1.6, .6, .12))]
    return Scene(join(parts), Segments.join(seg), [Light(np.array([-.01, -.012, -.12]), np.array([.55, .60, .75]) * .010, .05), Light(np.array([0, -.03, .09]), np.array([1.0, .8, .55]) * .006 * hot, .05)])


# ------------------------------------------------------------------------------------------------------------------------------------------ S20 the bridge
@lru_cache(1)
def _city():
    rng = np.random.default_rng(61)
    out = [ground(9000, 0, (.02, .025, .03), water=True)]
    lamps = []
    for sgn in (-1, 1):
        out.append(box((sgn * 150 if sgn > 0 else -2500, -2500, -2), (2500 if sgn > 0 else -150, 2500, 3), (.05, .05, .055)))
        for _ in range(420):
            x, y = sgn * (165 + 620 * rng.uniform() ** 1.3), rng.uniform(-300, 1300)
            w, d, h = rng.uniform(12, 30), rng.uniform(12, 30), rng.uniform(10, 34) + (rng.uniform(40, 130) if rng.uniform() < .12 else 0)
            out.append(box((x, y, 3), (x + w, y + d, 3 + h), np.array([.10, .10, .115]) * rng.uniform(.6, 1.3)))
            fx = x if sgn > 0 else x + w
            for _ in range(int(h / 3.2)):
                zz, yy = 5 + rng.uniform(0, h - 3), y + rng.uniform(1, d - 3)
                lamps.append([(fx - sgn * .15, yy, zz), (fx - sgn * .15, yy + 1.7, zz), (fx - sgn * .15, yy + 1.7, zz + 1.5)])
                xx = x + rng.uniform(1, w - 3)
                lamps.append([(xx, y - .15, zz), (xx + 1.7, y - .15, zz), (xx + 1.7, y - .15, zz + 1.5)])
        for y in range(-300, 1300, 16):
            out.append(ball((sgn * 151, y, 8), .8, DARK, LANTERN * 3, 6))
    m = Mesh.of(lamps, DARK, (1.0, .66, .32))
    m.glow *= rng.uniform(.4, 2.2, (len(m.tri), 1))
    deck = (.022, .024, .032)
    out += [m, box((-420, -13, 29), (420, 13, 32), deck), [box((sgn * 92 - 2.5, yy - 2.5, 0), (sgn * 92 + 2.5, yy + 2.5, 128), (.30, .30, .33)) for sgn in (-1, 1) for yy in (-13.5, 13.5)], [box((sgn * 92 - 2, -13, h), (sgn * 92 + 2, 13, h + 5), (.30, .30, .33)) for sgn in (-1, 1) for h in (72, 120)]]
    for sgn in (-1, 1):
        for yy in (-13, 13):
            for k in range(1, 11):
                for way in (-1, 1):
                    out.append(beam((sgn * 92, yy, 124 - 5.2 * (10 - k) * .8), (sgn * 92 + way * 8.6 * k, yy, 32), .30, (.42, .42, .46), np.array([.34, .19, .07])))
    out += [ball((x, yy, 33.4), .45, DARK, LANTERN * 4, 6) for x in range(-410, 411, 12) for yy in (-12.6, 12.6)]
    return join(out)


def s20(t, s):
    return Scene(_city())


# ------------------------------------------------------------------------------------------------------------------------------------------- S21 the bird
@lru_cache(1)
def _bird():
    """Outline and feathers of the Lạc bird of the Đông Sơn drums, wings in three positions. Units: wing span 1. Threads as (body, wing) lists."""
    body = [[(-.50, .020), (-.36, .034), (-.27, .055), (-.21, .085), (-.15, .080), (-.10, .055), (0, .050), (.12, .040), (.20, .020), (.34, .012), (.50, -.030)],
            [(-.50, .020), (-.35, .018), (-.26, .022), (-.20, .030), (-.12, .000), (0, -.028), (.12, -.020), (.20, -.004), (.34, -.030), (.50, -.030)],
            [(-.21, .085), (-.14, .118), (-.05, .128), (.02, .118)], [(-.20, .078), (-.12, .098), (-.04, .104)], [(.20, .008), (.36, -.006), (.50, -.030)], [(.18, -.002), (.34, -.020), (.48, -.060)], [(.17, .014), (.34, .030), (.50, .010)]]
    root0, root1 = np.array([-.09, .045]), np.array([.10, .035])
    return body, root0, root1


@lru_cache(1)
def _drone_plan():
    """33 615 seats: a share of the body, a share of the wing (which feather, how far out)."""
    n = 33615
    i = np.arange(n)
    part = rnd.uniform(77, i, 1)
    return n, i, part, rnd.uniform(77, i, 2), rnd.uniform(77, i, 3), rnd.gauss(77, i, 4), rnd.gauss(77, i, 5)


def drones(t, d):
    """Positions (33615, 3) and colours (33615, 3) of the drones at film second t."""
    n, i, part, u, v, ja, jb = _drone_plan()
    body, r0, r1 = _bird()
    flap = np.sin(2 * np.pi * (t - d["t0"]) / 1.0)
    x, z, rgb = np.zeros(n), np.zeros(n), np.zeros((n, 3))
    onbody = part < .40
    which = (u * len(body)).astype(int)
    for k, path in enumerate(body):
        m = onbody & (which == k)
        q = np.array(path)
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
        x[m], z[m] = np.interp(v[m] * s[-1], s, q[:, 0]), np.interp(v[m] * s[-1], s, q[:, 1])
    rgb[onbody] = colour("gold") * 1.3
    wing = ~onbody
    f = np.floor(u[wing] * 15) / 14                                                   # 15 feathers, from the front edge to the back
    root = r0 + (r1 - r0) * f[:, None]
    ang = np.radians(94 - 34 * f + flap * (30 - 8 * f))
    reach = (.40 - .13 * f) * (1 - .10 * abs(flap))
    w = v[wing] ** .85
    curl = .10 * w ** 2 * (1 - flap * .5)
    x[wing], z[wing] = root[:, 0] + reach * w * np.cos(ang) + curl, root[:, 1] + reach * w * np.sin(ang)
    mix = w[:, None]
    rgb[wing] = colour("gold") * (1 - mix) + np.array([1.0, .97, .90]) * 1.15 * mix
    eye = (part > .398) & (part < .40)
    x[eye], z[eye], rgb[eye] = -.225 + .004 * ja[eye], .062 + .004 * jb[eye], (.9, 1, 1)
    p = np.stack([x * d["width"] + ja * .8, jb * 3.0, z * d["width"] + jb * .8], -1) + np.array(d["centre"], float)
    # Scattered lights find their places, later they drift apart again. Time is compressed: a real swarm needs about a minute.
    stray = np.stack([np.clip(rnd.gauss(79, i, 1), -1.9, 1.9) * 62, rnd.gauss(79, i, 2) * 12, np.clip(rnd.gauss(79, i, 3), -1.7, 1.7) * 52], -1)
    seat = rnd.uniform(78, i, 1)
    own = smooth(0, 1, np.clip(smooth(d["t0"], d["form"], t) * 1.5 - .5 * seat, 0, 1))[:, None]
    away = smooth(0, 1, np.clip(1.6 * (t - d["open"]) / (d["opened"] - d["open"]) - .6 * seat, 0, 1))[:, None]
    shine = .10 + 1.6 * rnd.uniform(80, i, 1) ** 6                                      # single lights are of uneven brightness, the bird is even
    return p + stray * (1 - own) + stray * (.9, 1, .9) * away, rgb * (own * (1 - away) + (1 - own) * shine[:, None] + away * shine[:, None] * (1 - .7 * away))


@lru_cache(1)
def _promenade():
    rng = np.random.default_rng(71)
    out = [ground(6000, 0, (.02, .025, .03), water=True), box((-600, -470, -1), (600, -392, .7), (.06, .06, .065)), box((-1500, 210, -1), (1500, 900, 3), (.05, .05, .055))]
    lamps = []
    for x in np.arange(-620, 620, 19):
        w, h = rng.uniform(10, 18), rng.uniform(12, 40) + (rng.uniform(40, 90) if rng.uniform() < .14 else 0)
        out.append(box((x, 225, 3), (x + w, 245, 3 + h), (.09, .09, .10)))
        for _ in range(int(h / 2.6)):
            xx, zz = x + rng.uniform(1, w - 2), 5 + rng.uniform(0, h - 3)
            lamps.append([(xx, 224.7, zz), (xx + 1.6, 224.7, zz), (xx + 1.6, 224.7, zz + 1.5)])
    m = Mesh.of(lamps, DARK, (1.0, .62, .30))
    m.glow *= rng.uniform(.4, 1.8, (len(m.tri), 1))
    return join(out, m, crowd(70, (-24, 24), (-421, -397), .7, 72, turn=180, up=.35))


def s21(t, s):
    d = s["drones"]
    p, rgb = drones(t, d)
    return Scene(_promenade(), dots(p, rgb * d["power"] * smooth(d["t0"] - .2, d["t0"] + .3, t), .20), [Light(np.array(d["centre"], float), colour("gold") * d["power"] * 33615 * .25, 90)])
