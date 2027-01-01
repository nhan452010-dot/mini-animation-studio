"""A moving glass spatula with a pinch of crushed crystals."""
import numpy as np


TIP = np.array([.01, -.004, .05])


def glass(n):
    # Fire scatters inside the rod, particularly at grazing angles.
    rim = n.new("ShaderNodeFresnel").outputs[0]
    gloss = n.bsdf("glossy", (.94, .98, 1., 1.), .086)
    body = n.mixs(.8, n.bsdf("trans", (.16, .17, .18, 1)), n.bsdf("transp", (.96, .97, .98, 1)))
    n.out(n.mixs(n.add(.09, rim), body, gloss))


def build(scene):
    from realkit import bl, geo
    rod = bl.material("glass", glass)
    salt = bl.material("crystals", lambda n: n.out(n.principled(Base_Color=(.8, .8, .78, 1), Roughness=.22, IOR=1.54)))
    x = np.array([-8, -7.7, -7, -5, 0, 7, 11, 15, 20, 26, 30, 47, 49, 51, 53, 58, 63, 160, 260])
    z = np.array([1, 1, .7, .35, 0, .2, 1, 2.3, 4.7, 7, 8.3, 13.6, 14.2, 14.8, 15.4, 17, 18.5, 48, 78])
    wide = np.array([1, 2.3, 3.4, 5, 5.5, 5.1, 4.6, 3.6, 2.5, 2, 2, 2, 2.6, 2.6, 2, 2, 2, 2.7, 2.7])
    thick = wide.copy()
    thick[:9] = [.2, .46, .68, .92, 1., 1., 1.1, 1.4, 1.85]
    points = TIP + np.column_stack([x, x*.066, z])*.001
    g = geo.Geo()
    g.add(*geo.tube(points, np.column_stack([wide, thick])*.001, n=64, ref=(0, 0, 1)))
    bl.obj("spatula", bl.mesh("spatula", g, [rod]))
    rng = np.random.default_rng(312)
    g = geo.Geo()
    for _ in range(210):
        a, r = rng.uniform(0, 2*np.pi), np.sqrt(rng.uniform())
        p = np.array([6*r*np.cos(a), 3.7*r*np.sin(a), 1.22 + (1-r)*rng.uniform(2, 4)])
        size = rng.uniform(.38, 1.17, 3)
        v, tri, q = geo.box(*size, bevel=.06)
        g.add(TIP + (p + v @ geo.rot(rng.normal(size=3), a))*.001, tri, q)
    bl.obj("pinch", bl.mesh("pinch", g, [salt], smooth=False))
