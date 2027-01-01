"""Castel Sant'Angelo and the Ponte, before the angels. Heights above the Tiber."""
import numpy as np

from kits import world
from kits.world import people


def build(scene):
    from realkit import bl, geo

    rng = np.random.default_rng(1481)
    g, warm = geo.Geo(), geo.Geo()

    def masonry(n, rgb):
        weather = n.noise(n.v("MULTIPLY", n.coord(), (.38, .38, .12)), detail=5)
        pits = n.noise(n.coord(), scale=6, detail=3)
        tint = n.mix(n.mr(weather, .27, .68), (*(.25 * rgb), 1), (*rgb, 1))
        n.out(n.bsdf("diffuse", tint, normal=n.bump(pits, .65, .12)))

    colours = [(.56, .45, .35), (.34, .17, .094), (.07, .041, .025), (.17, .12, .08), (.25, .19, .14), (.018, .014, .014)]
    mats = [bl.material(f"wall{i}", lambda n: masonry(n, np.array(rgb))) for i, rgb in enumerate(colours)]
    glow = bl.material("firelight", lambda n: n.out(n.bsdf("emit", (1., .36, .065, 1), 3.5)))

    def box(x, y, z, w, d, h, m=0, a=0):
        v, t, q = geo.box(w, d, h)
        if a:
            v = v @ geo.rot([0, 0, 1], a).T
        (g if m >= 0 else warm).add(v + [x, y, z + h / 2], t, q, mat=max(m, 0))

    def rod(p, q, r, m=2):
        g.add(*geo.tube([p, q], [r, r]), mat=m)

    def round_wall(x, y, z, r, h, m=1, taper=0):
        g.add(*geo.tube([[x, y, z], [x, y, z + h]], [r, r - taper], n=112 if r > 10 else 48), mat=m)

    def ring(x, y, z, radius, count, w, d, h, m=0):
        for a in np.arange(count) * 2 * np.pi / count:
            box(x + radius * np.sin(a), y - radius * np.cos(a), z, w, d, h, m, a)

    # The square and drum are measured independently of their parapets.
    box(0, 90, -2, 800, 296, 5, 3)
    box(6, -7, 3, 89, 89, 15, 1)
    for z, h in ((3, 2), (7, .4), (15, .35), (17, 1)):
        box(6, -7, z, 90, 90, h)
    for x in np.linspace(-37, 49, 32):
        box(x, -51.5, 18, 1.45, 1.4, 1.55, 4)
        box(x, -51.55, 16.2, .6, 1, .8)
    for x in np.arange(-30, 44, 6):
        box(x, -51.53, 10, 1.1, .1, 2.3, 5)
        box(x, -51.65, 12.3, 1.6, .44, .36)
        if rng.random() < .55:
            box(x, -51.61, 10.4, .5, .08, 1.5, -1)
    for x in (-38, 50):
        round_wall(x, -50, 2, 8, 6, 4, 1.6)
        round_wall(x, -50, 8, 6.4, 12)
        for z, h in ((8, .6), (18, .4), (19, 1.65)):
            round_wall(x, -50, z, 6.95, h, 0)
        ring(x, -50, 20.65, 6.3, 15, 1.6, 1.25, 1.8)
        ring(x, -50, 13, 6.4, 10, .55, .2, 1.8, 5)
    round_wall(6, 0, 18, 32, 21)
    for z, h, r in ((18, 2, 32.5), (23, .6, 32.5), (32, .48, 32.2), (36.5, .65, 32.7), (38, 2, 33), (40, .5, 33.4)):
        round_wall(6, 0, z, r, h, 0)
    ring(6, 0, 40.5, 32.6, 66, 1.8, 1.5, 1.85)
    ring(6, 0, 37, 32, 132, .62, 1.75, 1.4, 4)
    ring(6, 0, 33.3, 32, 44, 1.15, .24, 2, 5)
    ring(6, 0, 33, 32, 44, 1.6, .76, .36)
    for i, a in enumerate(np.arange(-12, 13) * np.pi / 24):
        x, y = 6 + 32 * np.sin(a), -32 * np.cos(a)
        box(x, y, 25, 1.55, .24, 3.35, 5, a)
        box(x, y, 28.35, 2.3, .85, .4, 0, a)
        if i % 3 == 0:
            box(x, y, 25.45, .78, .31, 2.65, -1, a)
    for w, z, h in ((23, 40, 9), (12, 49, 5)):
        box(6, 0, z, w, w * .8, h, 4)
        box(6, 0, z + h - .7, w + 1, w * .8 + 1, .8)
        for x in np.arange(7 - w / 2, 6 + w / 2, 2.9):
            box(x, -w * .4, z + 1.1, 1.3, .2, h - 2.55, 5)
            box(x, -w * .4, z + 1.2, .68, .26, h - 2.8, -1)
            box(x, -w * .4, z + h, 1.42, 1.1, 1.22)
    rod((6, 0, 54), (6, 0, 59), .17)

    # Five vaults recede towards the castle. Individual voussoirs catch the grazing light.
    start, step = np.array([-24, -53]), np.array([-16, -17])
    length = np.linalg.norm(step)
    along = step / length
    across = np.array([-along[1], along[0]])
    angle = np.arctan2(*along[::-1])
    for i in range(5):
        mid = start + (i + .5) * step
        box(*mid, 9.6, length, 8.7, 1.8, 4, angle)
        for side in (-1, 1):
            box(*(mid + side * across * 4.2), 11.4, length, .7, 1, 0, angle)
            box(*(mid + side * across * 4.2), 10.75, length, 1., .48, 0, angle)
        for a, b in zip(np.arange(25), np.arange(1, 26)):
            def wedge(theta, r, v):
                t = theta * np.pi / 25
                h = r * np.sin(t) if r else 9.61
                return [*(mid + along * (r or 10.9) * np.cos(t) + across * v), h]
            for inner, outer, depth, mat in ((9.35, 10.9, 4.52, rng.choice([0, 4])), (10.9, 0, 4.3, 1)):
                v = [wedge(t, r, d) for d in (-depth, depth) for t, r in ((a, inner), (b, inner), (b, outer), (a, outer))]
                g.add(v, quads=[[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [2, 6, 7, 3]], mat=mat)
        foot = mid + step * .5
        box(*foot, -1, 4.15, 8.9, 10.7, 4, angle)
        for z in (2, 4, 8, 9.3):
            box(*foot, z, 4.46, 9.15, .47, 0, angle)
        for j in range(5):
            box(*(mid + along * (j - 2) * 4.6 + across * 4.2), 12.4, .51, .74, .39, 4, angle)
        round_wall(*foot, -.5, 5.2, 4.3, 3, 1.3)

    for x in np.arange(-285, 287, 11):
        if abs(x - 6) < 49:
            continue
        y, top = rng.uniform(-25, -17), rng.uniform(10, 15)
        box(x, y + 8, 3, 11, 16, top - 3, 4)
        box(x, y + 8, top, 11.7, 17, .55, 2)
        for k in range(3):
            box(x + k * 3 - 3, y, top - 4.2, 1.1, .2, 1.8, rng.choice([-1, 5, 5]))
        z = rng.uniform(11, 25)
        box(x, 16, 3, 10, 15, z, 3)
        box(x, 16, z + 3, 11, 16, .7, 2)
        box(x - 2, 14, z + 3, 1.3, 1, rng.uniform(1, 4), 2)
        for k in range(4):
            box(x + 2.6 * k - 4, 8.44, z - 1, .74, .18, 1.42, rng.choice([5, 5, 5, -1]))
        if rng.random() < .11:
            height = rng.uniform(23, 40)
            box(x, 46, 3, 7, 7, height, 4)
            for h in (height - 6, height + 2):
                box(x, 46, h, 7.8, 7.8, .81)
            for u in (-2, 0, 2):
                box(x + u, 42.46, height - 4, 1, .21, 5, 5)
            if rng.random() < .55:
                round_wall(x, 46, height + 3, 4.7, rng.uniform(3, 11), 2, 4.6)
            else:
                for u in (-3, -1, 1, 3):
                    box(x + u, 42.8, height + 3, 1, 1, 1.6)
    # The launch batteries stand on an irregular stone retaining wall.
    for side in (-1, 1):
        for i in range(13):
            x = 6 + side * (57 + i * 10)
            box(x, -29, 2, 10, 7, 10, 3)
            box(x, -29, 11, 10, 7.8, .7, 0)
            for j in range(4):
                box(x - 4 + j * 2.51, -32.4, 12, 1.22, 1.06, 1.38, 4)
                box(x - 4 + j * 2.51, -32.52, 7, .61, .25, 1.47, rng.choice([-1, 5, 5, 5]))
    for x in np.arange(-27, 43, 3.82):
        box(x, -51.57, 7.4, .45, .35, 7.6, 4)
    for z in np.arange(21, 36, .79):
        round_wall(6, 0, z, 32.04, .067, 4)
    # Small apertures above water outline the skiff.
    for x in (1, 3, 7, 12, 14, 16):
        box(x, -52.09, 4.12, .38, .23, .75, -1)

    folk = people.figures(["cap", "hood", "gown", dict(who="tam", arms="point", hat="cap", robe=.55)])
    for side in (-1, 1):
        bank = -10 + side * 4.1
        for k in range(36):
            box(bank + side * 5, -197.9 + k * .26, -.15, 10, .25, .45, 2)
        for y in (-197, -192, -189):
            round_wall(bank, y, -.2, .13, 1.12, 2)
        places = [(bank + side * (j * .94 + rng.uniform(.4, .78)), -196.8 + i * 1.8 + rng.uniform(-.3, .3), .3)
                  for i in range(5) for j in range(5) if rng.random() < .77]
        people.crowd(f"crowd{side}", folk[:3] + folk[:2] + folk, places, side * 21 + rng.uniform(-18, 18, len(places)), seed=20 + side)

    # The little skiff is the only interruption of the reflection.
    u = np.linspace(-1, 1, 18)
    for side in (-1, 1):
        edge = np.column_stack((-6 + 3.6 * u, -167 + side * .86 * (1 - u ** 2), .49 + .43 * u ** 4))
        for p, q in zip(edge, edge[1:]):
            g.add([p, q, q * [1, 1, 0], p * [1, 1, 0]], quads=[[0, 1, 2, 3]], mat=2)
        g.add(*geo.tube(edge, np.full(len(u), .075)), mat=3)
    rod((-3.1, -167, 0), (-3.1, -167, 1.22), .038)
    box(-3.1, -167, .86, .12, .15, .19, -1)
    rod((-6, -167, .9), (-8.5, -168.5, -.1), .045)
    people.crowd("boat", folk[:2], [(-7, -167, .28), (-5, -167, .28)], [18, -26])
    bl.obj("Rome", bl.mesh("Rome", g, mats, smooth=False))
    bl.obj("lamps", bl.mesh("lamps", warm, [glow], smooth=False), lightgroup="own")
    world.river([(-500, -230), (500, -230), (500, 0), (-500, 0)])
