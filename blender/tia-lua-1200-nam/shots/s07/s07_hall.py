"""Palace joinery. Origin at floor level in the middle of the seat."""
import numpy as np

WOOD, GOLD, RED, INK, PAPER, STONE = range(6)
SCREEN = 1.75


def materials():
    from realkit import bl
    def paint(name, rgb, rough, metal=0.):
        return bl.material(name, lambda n: n.out(n.principled(Base_Color=(*rgb, 1), Metallic=metal, Roughness=rough)))
    return [paint("rosewood", (.085, .021, .01), .33), paint("worn leaf", (.74, .39, .08), .31, .66),
            paint("cinnabar", (.29, .019, .008), .32), paint("silk", (.004, .002, .002), .74),
            paint("screen", (.51, .32, .17), .91), paint("slate", (.042, .032, .033), .17, .34)]


def dais():
    from realkit import geo
    g = geo.Geo()
    def box(at, size, mat):
        g.add(*geo.box(*size, center=at, bevel=.004), mat=mat)

    box((0, SCREEN + .04, 3), (10, .08, 6), PAPER)
    for x in [-3.9, -2.6, -1.3, 1.3, 2.6, 3.9]:
        box((x, SCREEN - .012, 3), (.045, .04, 6), WOOD)
    for side in (-1, 1):
        g.add(*geo.tube([(side * 3.45, .6, 0), (side * 3.45, .6, 6)], .29, 36), mat=RED)
        x = .77 * side
        for y in (-.38, .36):
            box((x, y, .4), (.115, .115, .8), WOOD)
            for z in (.045, .31, .68, .78):
                box((x, y, z), (.13, .13, .04), GOLD)
        box((x, 0, .77), (.14, .99, .08), WOOD)
        box((x, -.01, .81), (.15, 1, .02), GOLD)
    box((0, .37, .73), (1.56, .12, .65), WOOD)
    box((0, .37, 1.07), (1.72, .15, .035), GOLD)
    box((0, 0, .395), (1.69, .92, .11), RED)
    for z in (.34, .438):
        box((0, 0, z), (1.705, .935, .02), GOLD)
    return g


def stage(scene):
    from realkit import bl, geo
    scene.cycles.max_bounces = 1
    scene.cycles.diffuse_bounces = 0
    g = dais()
    g.add(*geo.box(18, 18, .1, center=(0, 0, -.05)), mat=STONE)
    bl.obj("audience", bl.mesh("screen and seat", g, materials(), smooth=False))


def empress(rise, open_):
    """Front and back contours of one gown, in metres. The knees stay over the feet as the shoulders come forward."""
    y = -.18 - .42 * rise
    shoulder = .95 + .435 * rise
    a = np.arange(48) * np.pi / 24
    def oval(x, z, w, h):
        return np.column_stack((x + w * np.cos(a), np.full_like(a, y), z + h * np.sin(a)))

    def silk(points):
        return np.array([(x, y, z) for x, z in points])

    parts = [oval(0, shoulder + .183, .105, .143), oval(0, shoulder + .31, .135, .102),
             silk([(-.065, shoulder), (-.052, shoulder + .14), (.052, shoulder + .14), (.065, shoulder)]),
             silk([(-.23, shoulder - .04), (0, shoulder + .025), (.23, shoulder - .04), (.16, shoulder - .4), (.395, .015), (-.395, .015), (-.16, shoulder - .4)])]
    for side in (-1, 1):
        u = open_
        wing = silk([(.11, shoulder), (.23, shoulder), (.39 + .34*u, shoulder - .27 + .48*u),
                     (.46 + .86*u, shoulder - .63 + 1.07*u), (.4 + .54*u, shoulder - .79 + .48*u), (.15, shoulder - .46)])
        wing[:, 0] *= side
        parts.append(wing)
        parts.append(oval(.13 * side, shoulder + .31, .06, .06))
    return parts
