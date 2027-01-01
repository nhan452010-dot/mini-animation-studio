"""The same eaves, front wall and mountain in both exposures."""
import numpy as np


def whole(scene):
    workshop(False)


def broken(scene):
    workshop(True)


def pitch(x, y):
    return 3.03 + 1.72 * (1 - abs(y) / 2.85) ** 1.55 + .38 * (abs(x) / 4) ** 5


def workshop(opened):
    from realkit import bl, geo
    g = geo.Geo()
    colours = [(.085, .041, .02), (.16, .075, .036), (.048, .044, .04), (.1, .087, .069), (.029, .045, .026)]
    mats = [bl.material(str(i), lambda n: n.out(n.principled(Base_Color=(*rgb, 1), Roughness=.68))) for i, rgb in enumerate(colours)]

    def box(pos, scale, m=0):
        g.add(*geo.box(*scale, pos, bevel=.009), mat=m)

    def pole(a, b, r, m=0):
        g.add(*geo.tube([a, b], r), mat=m)

    box((0, 2, -.18), (52, 27, .34), 3)
    box((0, 2.1, 1.5), (6.4, .15, 3), 1)
    box((0, -2, 2.81), (6.95, .25, .38))
    for s in (-1, 1):
        box((s*3.16, 0, 1.5), (.13, 4, 3))
        for x in (.91, 2.95):
            box((s*x, -2, 1.5), (.61, .15, 3), 1)
        for z in (.48, 2.59):
            box((s*1.93, -2, z), (1.5, .17, .98), 1)
        for x in (.77, 3.12):
            pole((s*x, -2.23, 0), (s*x, -2.23, 3.12), .12)
        for x in np.linspace(-4, 4, 25):
            y = np.linspace(0, 2.85, 9)
            if not opened or abs(x) > 3.65 or abs(x) < .1:
                for a, b in zip(y, y[1:]):
                    pole((x, s*a, pitch(x, a)), (x, s*b, pitch(x, b)), .075)
            for j, (a, b) in enumerate(zip(y, y[1:])):
                if opened and j < 7:
                    continue
                v = [(u, s*w, pitch(u, w)+.062) for u, w in ((x-.168, a), (x+.168, a), (x+.168, b), (x-.168, b))]
                g.add(v, quads=[[0,1,2,3]], mat=2)
                pole(v[0], v[3], .052, 2)
        box((0, s*2.56, 3), (8.05, .16, .18))
        for x, y, h in [(6, -1, 7), (8, 4, 11), (11, 9, 12)]:
            pole((s*x,y,0), (s*x,y,h), [.23,.02])
    bl.obj("workshop", bl.mesh("wood", g, mats, smooth=False))
