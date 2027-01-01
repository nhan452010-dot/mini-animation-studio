"""Courtyard, looking through the front door on the last evening of the year."""
from kits.world import people


def house(scene):
    from realkit import bl, geo

    def timber(name, colour, light=False):
        return bl.material(name, lambda n: n.out(n.bsdf("emit" if light else "diffuse", (*colour, 1))))
    beam = timber("teak", (.048, .024, .013))
    paper = timber("paper", (.35, .006, .002), True)
    wall = timber("limewash", (.36, .225, .15))
    light = timber("room", (1, .48, .17), True)

    def block(p, size, mat):
        g = geo.Geo()
        g.add(*geo.box(*size, center=p, bevel=.007))
        ob = bl.obj(mat.name, bl.mesh("wood", g, [mat], smooth=False))
        if mat in (paper, light):
            ob.lightgroup = "own"

    block((0, 8.95, .7), (10, .2, 3.3), light)
    block((0, 8, 2.23), (10, .16, .51), wall)
    block((0, 7.7, 2.31), (10, .85, .16), beam)
    for s in (-1, 1):
        block((s*.97, 8, 1), (.72, .2, 2.1), wall)
        block((s*.87, 7.87, 1.29), (.19, .022, 1.34), paper)
        block((s*2.09, 8, .32), (1.55, .2, .89), wall)
        block((s*4, 8, .85), (2.32, .2, 2.5), wall)
        for x in [.6, 1.36, 2.83]:
            block((x*s, 7.86, 1), (.102, .16, 2.12), beam)
        for x in [1.68, 2.08, 2.48]:
            block((s*x, 7.93, 1.4), (.044, .04, 1.25), beam)
        for z in [.78, 1.73, 2.02]:
            block((s*2.08, 7.87, z), (1.5, .12, .065), beam)
    block((0, 4, -.057), (16, 12, .11), beam)
    meshes = people.figures(["sit", "watch3", "child", "watch2"])
    for mesh, x, yaw in zip(meshes, [-1.86, .21, -.24, 2.3], [157, 135, -60, -130]):
        ob = bl.obj("family", mesh)
        ob.location = (x, 8.35, 0)
        ob.rotation_euler.z = yaw * .017453293
