"""The same folded garment intercepts camera rays and the floor beam."""
import sys

import numpy as np
from numpy import cos, pi, sin

from film import HERE, sample

SILK, JEWEL, BROCADE, HAIR = range(4)


def empress(t, rise):
    sys.path.insert(0, str(HERE.parents[1] / "styles" / "realistic" / "blender"))
    from realkit import geo
    g = geo.Geo()
    r, spread = sample([rise-.15, rise, rise+.28, rise+.53, rise+.8],
                       [[0., 0.], [.13, .04], [.69, .28], [1., .66], [1., 1.]], t)
    y, h = -.18-.42*r, .94+.435*r
    sphere, faces = geo.icosphere(2)

    def bead(x, z, w, d, b, mat=JEWEL):
        g.add(sphere*[w, d, b]+[x, y, z], faces, mat=mat)

    bead(0, h+.183, .103, .106, .133, HAIR)
    bead(0, h+.288, .132, .122, .094, HAIR)
    bead(0, h+.365, .089, .087, .069, HAIR)
    g.add(*geo.tube([(0, y, h-.05), (0, y, h+.14)], [.066, .051], 36), mat=HAIR)

    def cloth(x, depth, z, mat=SILK):
        v = np.stack(np.broadcast_arrays(x, y+depth, z), -1)
        g.add(v, quads=geo.grid_quads(*v.shape[:2]), mat=mat)

    # Bias-cut skirt gathered at the waist. Knees carry the cloth forward when seated.
    a = np.arange(192)*pi/96
    s = np.linspace(0, 1, 104)[:, None]
    knee = (1-r)*np.exp(-((s-.51)/.18)**2)
    waist = .052*np.exp(-((s-.72)/.11)**2)
    width = .194+.223*(1-s)**1.68+.017*sin(14*s)-waist+.044*knee
    folds = (.012+.026*(1-s))*(sin(13*a+3*s+sin(6*s+4*a))+.36*sin(23*a-6*s))
    cloth((width+folds)*cos(a), (.76*width+folds)*sin(a)-.24*knee-.19*(1-r)*(1-s),
          .014+s*(h-.002)+.012*cos(9*a)*(1-s)-.046*s**10*cos(a)**2)
    for j in range(3):
        b = np.linspace(0, pi, 14)[:, None]
        radius = .081+j*.034+.029*cos(b)
        cloth(radius*cos(a), radius*sin(a)-.018, h+.05-.045*j-.032*cos(b)-.16*np.maximum(0, -sin(a))**5+.009*sin(b), BROCADE)
    for side in (-1, 1):
        # Seven overlapping leaves. Elliptical cross sections roll around each seam.
        s = np.linspace(0, 1, 96)[:, None]
        a = np.arange(48)*pi/24
        for j in range(7):
            f = j/6
            reach = .42+spread*(1.06-.42*f+.048*sin(2*j))
            x = .105+(reach-.105)*s
            low = -.126-.56*s-.09*f+.16*np.exp(-((s-.08)/.17)**2)
            lift = .035-.24*f+(.47-.41*f)*s**2.7+.072*sin(5*s+f)-.13*f*s
            lift += .105*s**3-.105*sin(pi*s)+.048*sin(8*s+3*f)*s+(.082-.26*f)*s**4
            x *= 1+.08*sin(11*f)*s**4*spread
            top = h+(1-spread)*low+spread*(lift+.041*sin(11*s+f*3)+.011*sin(21*s+f*2))
            width = (.175+.09*s)*np.sqrt(1-.999*s**5)
            down = (1-cos(a))*.5
            seam = .028*sin(8*s+j)+.08*s+.12*f-.076+.041*sin(14*s+3*f)
            pleat = .013*sin(3*a+5*s+j)+.007*sin(6*a-7*s)
            cloth(side*(x-.17*s*(1-s)*down+.018*sin(12*s+f*4)*down),
                  seam+(.055+pleat+.021*sin(6*s))*sin(a)*width/.19,
                  top-width*down+.012*sin(14*s+2*f)*down, BROCADE if j==0 else SILK)

        bead(side*.115, h+.231, .035, .026, .045, HAIR)
        for j in range(5):
            x, z = side*(.125+j*.033), h+.48-.026*j
            g.add(*geo.tube([(side*.075, y, h+.268), (x, y, z-.04), (x, y, z)], [.026, .014, .006], 16), mat=JEWEL)
            bead(x, z, .015, .013, .014)
            if j >= 2:
                end = z-.118-.036*(j % 2)
                g.add(*geo.tube([(x, y, z), (x, y, end)], .003, 10), mat=JEWEL)
                bead(x, end, .009, .008, .017)
        for j in range(3):
            x, end = side*(.142+j*.014), h+.071+j*.027
            g.add(*geo.tube([(x, y, h+.263), (x, y, end)], .0035, 10), mat=JEWEL)
            bead(x, end, .008, .008, .012)
    return g
