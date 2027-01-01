"""A moving glass spatula with a pinch of crushed crystals."""
from functools import lru_cache

import cv2
import numpy as np

from film import Camera, camera_at
from kits import world
from kits.pyro.flight import smooth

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


@lru_cache(1)
def plate(size, samples):
    from shots.s11.shot import LAMP, S
    w, h = size
    cam = camera_at(S, S["t0"])
    band = 2*int(h*.32)
    angle = np.degrees(2*np.arctan(.5*band / cam.focal(h)))
    crop = Camera(cam.pos, cam.right, cam.up, cam.forward, angle)
    return world.plates("s11-rod", build, crop, (w, band), [LAMP], heart=(0, 0, 0), spp=samples, shine=True)


def offset(t, hits):
    # Ease the first entry in from outside the frame, then pause before each test.
    retreat = min(smooth(0, .3, abs(t-s)) for s in hits) if t < hits[-1] else 0
    return .075*retreat + .14*smooth(.30, .62, hits[0]-t)


def lay(view, cam, size, samples, lights, look, t, hits):
    if t < hits[0] - .62:
        return
    source = plate(size, samples)
    w, h = size
    scale = cam.focal(h)/cam.view(TIP)[2]
    zoom = cam.focal(h)/source.cam.focal(source.z.shape[0])
    distance = offset(t, hits)
    rod = world.relit(source, lights, source.cam, look)
    # At the tip the inverse-square falloff is much steeper than at the far end.
    x = (np.arange(w) - w/2)*zoom/scale
    rod.hdr *= ((x*x + .00032) / ((x + distance)**2 + .00032))[None, :, None]
    image = np.dstack([rod.hdr, 1-rod.sky])
    # Integrate the moving foreground over the open shutter.
    offsets = [offset(t + dt, hits) for dt in (-1/120, 1/120)]
    steps = 1 + int(abs(offsets[1]-offsets[0])*scale)
    layer = np.zeros((h, w, 4), np.float32)
    for dx in np.linspace(*offsets, steps):
        matrix = np.array([[zoom, 0, (1-zoom)*w/2 + scale*dx], [0, zoom, (h-zoom*len(image))/2 - scale*dx*.267]])
        layer += cv2.warpAffine(image, matrix, size)
    layer /= steps
    view.hdr *= 1 - layer[..., 3:]
    view.hdr += layer[..., :3]
    view.z[layer[..., 3] > .04] = cam.view(TIP)[2]
