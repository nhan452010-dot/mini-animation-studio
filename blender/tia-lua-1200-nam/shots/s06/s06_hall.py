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


def empress(rise, opening):
    """Gown panels, comb, gold pins and falls of pearls. Corresponding knots in five poses let both the cloth and its cast shadow move without dissolves."""
    y = -.18 - .42 * rise
    h = .94 + .435 * rise
    a = np.arange(48) * np.pi / 24

    def oval(x, z, w, b, depth=0):
        return np.column_stack((x + w * np.cos(a), np.full_like(a, y + depth), z + b * np.sin(a)))

    def silk(points):
        return np.array([(x, y, z) for x, z in points])

    parts = [oval(0, h + .183, .103, .133), oval(0, h + .288, .132, .094), oval(0, h + .365, .089, .069),
             silk([(-.062, h), (-.05, h + .14), (.05, h + .14), (.062, h)]),
             silk([(-.23, h - .04), (0, h + .033), (.23, h - .04), (.16, h - .36), (.29, h - .67), (.405, .012), (-.405, .012), (-.29, h - .67), (-.16, h - .36)])]
    for side in (-1, 1):
        u = opening
        # A long split cuff. The upper seam leads and the folds below it lag progressively further behind.
        for j in range(7):
            f = j / 6
            s = np.linspace(0, 1, 38)
            reach = .42 + u * (1.06 - .42*f + .048*np.sin(2*j))
            x = .115 + (reach - .115) * s
            low = -.16 - .56*s - .09*f
            lift = .035 - .24*f + (.47 - .41*f) * s**2.7 + .072 * np.sin(5*s + f) - .13 * f*s
            z = h + (1-u)*low + u*lift
            w = (.175 + .09*s) * (1 - s**5)
            top = np.column_stack((side*x, y + .08*s + .029*np.sin(8*s + j), z))
            bottom = top + np.column_stack((-.17*side*s*(1-s), .025*s, -w))
            parts.append(np.vstack((top, bottom[::-1])))
        parts.append(oval(side*.115, h + .231, .035, .045))
        for j in range(5):
            x, z = side * (.125 + j * .033), h + .48 - .026*j
            parts.append(silk([(side*.05, h+.275), (x-.013, z-.04), (x, z), (x+.014, z-.04), (side*.105, h+.259)]))
            parts.append(oval(x, z, .015, .014))
            if j >= 2:
                end = z - .118 - .036*(j % 2)
                parts.append(silk([(x-.003, z), (x+.003, z), (x+.003, end), (x-.003, end)]))
                parts.append(oval(x, end, .009, .017))
        for j in range(3):
            x = side * (.142 + j*.014)
            parts.append(silk([(x-.004, h+.263), (x+.004, h+.263), (x+.003, h+.071+j*.027), (x-.003, h+.071+j*.027)]))
            parts.append(oval(x, h+.071+j*.027, .008, .012))
    return parts
