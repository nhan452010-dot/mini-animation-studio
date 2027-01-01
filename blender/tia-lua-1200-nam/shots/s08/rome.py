"""Castel Sant'Angelo and the Ponte, before the angels. Heights above the Tiber."""
import numpy as np

from kits import world


def build(scene):
    from realkit import bl, geo

    stone = bl.material("travertine", lambda n: n.out(n.bsdf("diffuse", (.38, .31, .23, 1))))
    g = geo.Geo()

    def box(x, y, z, w, d, h):
        g.add(*geo.box(w, d, h, center=(x, y, z + h / 2)))

    def round_wall(x, y, z, r, h):
        g.add(*geo.tube(np.array([[x, y, z], [x, y, z + h]], float), np.array([r, r]), n=96))

    box(0, 90, -2, 800, 296, 5)
    box(6, -7, 3, 89, 89, 15)
    round_wall(6, 0, 18, 32, 21)
    round_wall(6, 0, 39, 33, 2)
    box(6, 0, 41, 22, 19, 9)
    box(6, 0, 50, 10, 10, 4)
    for x in (-38, 50):
        round_wall(x, -50, 3, 7, 18)
    for side in (-1, 1):
        box(-11 + side * 9, -193, -1, 11, 9, 1.3)
    box(-6, -167, 0, 6, 1.6, .55)
    for x in range(-220, 230, 18):
        if abs(x) > 48:
            box(x, -9, 3, 17, 26, 10 + x % 7)
    for i in range(5):
        box(-31 - 15 * i, -61 - 17 * i, 9, 22, 22, 2)
        box(-24 - 15 * i, -53 - 17 * i, 0, 6, 6, 10)
    bl.obj("Rome", bl.mesh("Rome", g, [stone], smooth=False))
    world.river([(-500, -230), (500, -230), (500, 0), (-500, 0)])
