"""Palace joinery. Origin at floor level in the middle of the seat."""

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
