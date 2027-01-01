"""The distiller's bench. Dimensions on the lathe are millimetres."""
import numpy as np


def turn(name, at, profile, material, sides=96):
    from realkit import bl, geo
    r, z = np.array(profile).T / 1000
    g = geo.Geo()
    g.add(*geo.tube(np.column_stack((z*0, z*0, z)) + at, r, n=sides))
    bl.obj(name, bl.mesh(name, g, [material]))


def build(scene):
    from realkit import bl, geo
    metal = bl.material("brass", lambda n: n.out(n.principled(Base_Color=(.52, .31, .12, 1), Metallic=.68, Roughness=.32)))
    oak = bl.material("shelf", lambda n: n.out(n.bsdf("diffuse", (.10, .06, .04, 1))))
    bottle = bl.material("bottle", lambda n: n.out(n.principled(Base_Color=(.06, .06, .05, 1), Roughness=.14)))
    turn("reservoir", (0, 0, 0), [(53, -52), (58, -46), (55, -37), (39, -28), (18, -14), (14, -7), (17, -6), (16, 4), (5, 4.1)], metal)
    turn("wick", (0, 0, 0), [(4, 4), (4, 14)], oak)
    for x, y, h, r in [(-.216, .19, .145, .04), (-.135, .18, .102, .028), (.142, .17, .14, .032), (.234, .22, .16, .048)]:
        shape = np.array([(1, 0), (1, .57), (.91, .66), (.32, .77), (.32, .96), (.45, 1)]) * [r, h]
        turn("flask", (x, y, -.052), shape * 1000, bottle)
    g = geo.Geo()
    g.add(*geo.box(1.5, 1, .03, (0, .3, -.067)))
    g.add(*geo.box(1.5, .02, 1, (0, .65, 0)))
    bl.obj("bench", bl.mesh("bench", g, [oak], smooth=False))
