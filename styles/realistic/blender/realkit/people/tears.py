"""Tears that stand on the lower lids and do not fall: the end of many a joke.

p.perform(m, ("crushed", 2.4))
tears.well_up(p, 2.6, 3.3)                             # from the first shimmer to full

They catch the light of a lamp near the camera (shots.key). In a face of 12 % of the height of the picture they are hardly seen: there
the brows and the mouth must do it."""

import numpy as np
from scipy.ndimage import gaussian_filter1d as gauss

from .. import bl
from ..geo import Geo, smooth, tube

LID = np.array([24963, 24962, 24961, 24960, 24959, 24958, 24957, 24956, 24955, 24990, 24989])  # wet edge of the lower lid, right eye,
LIDS = (LID, LID - 204)  # from the nose outwards, and the left eye: vertices of the head


def _water(n):
    shine = n.principled(Base_Color=(0.03, 0.03, 0.035, 1), Roughness=0.10, Specular_IOR_Level=0.6, Coat_Weight=1.0, Coat_Roughness=0.05)
    n.out(n.adds(n.bsdf("transp", (0.88, 0.90, 0.92, 1)), shine))


def _shape(V, full, size):
    """The film of water on both lids and the bead in it, for a head with the vertices V. full: 0 to 1."""
    along, u = np.linspace(0, 1, len(LID)), np.linspace(0, 1, 40)
    bead = 0.0021 * size * full * np.exp(-(((u - 0.60) / 0.12) ** 2))
    film = 0.00105 * size * np.sin(np.pi * u) ** 0.5
    g = Geo()
    for ids in LIDS:
        C = gauss(np.stack([np.interp(u, along, V[ids, i]) for i in range(3)], 1), 2.0, axis=0, mode="nearest") + [0, -0.0005, 0.0003]
        r = np.maximum((film + bead) * min(1.0, 1.6 * full), 1e-5)
        g.add(*tube(C + np.outer(bead, [0, -0.45, -0.55]), np.stack([r, 1.25 * r], 1), 10))
    return g


def well_up(p, a, b, size=1.0):
    """Tears gather between seconds a and b and stay. After p.act() or p.perform(). size: 1.3 for a face that is small in the picture."""
    head, show = p.figure.head, p.show
    full = lambda t: float(smooth(a, b, np.float64(t)))
    o = bl.obj(f"{p.name}_tears", bl.mesh("tears", _shape(head.mesh.V, 0.0, size), [bl.material("tears", _water)]))
    o.parent, o.pass_index = head.root, 1

    def shown(second, blur=False):
        show(second, blur)
        bl.move(o.data, _shape(head.mesh.at(*p.face.at(p.frames[p.now])), full(second), size).arrays()[0])
        return p

    p.show = shown
    return p
