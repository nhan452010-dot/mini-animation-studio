"""Gold leaf in the screen weave. Coordinates stay in metres as the camera rises."""
from functools import lru_cache

import cv2
import numpy as np


@lru_cache(1)
def weave():
    # A sun sewn in alternating long and short stitches. Slightly buckled silk breaks the perfect symmetry.
    rng = np.random.default_rng(46)
    n = 2048
    leaf = np.zeros((n, n), np.float32)
    for scale, amount in [(12, .14), (48, .09), (180, .09), (786, .13), (n, .14)]:
        leaf += cv2.resize(rng.normal(size=(scale, scale)).astype(np.float32), (n, n), interpolation=cv2.INTER_CUBIC) * amount
    y, x = np.ogrid[-4:4:n*1j, -4:4:n*1j]
    a = np.arctan2(y, x).astype(np.float32)
    r = np.hypot(x, y).astype(np.float32) + .0035*leaf
    ring = lambda radius, width: np.exp(-((r-radius)/width)**2)
    rays = (.5+.5*np.cos(96*a + .5*np.sin(12*r)))**10
    petal = .5+.5*np.cos(24*a)
    filigree = ring(1.71, .008) + ring(1.744, .012) + ring(1.56+.115*petal, .009) + ring(1.8+.15*petal, .007)
    medallion = 1.3*np.exp(-(r/1.32)**4) + .51*rays*ring(1.3, .8) + 1.3*filigree
    return ((.014 + medallion) * np.clip(.98+leaf, .25, 2)).astype(np.float32)


def gild(view, cam, screen, body, wings, lit, rise):
    h, w = view.z.shape
    x = (np.arange(w, dtype=np.float32)+.5-w/2) / np.float32(cam.focal(h))
    y = (h/2-.5-np.arange(h, dtype=np.float32)[:, None]) / np.float32(cam.focal(h))
    def ray(k):
        return np.float32(cam.forward[k]) + np.float32(cam.right[k])*x + np.float32(cam.up[k])*y
    d = np.float32(screen-cam.pos[1])/ray(1)
    u, v = ray(0)*d, ray(2)*d+np.float32(cam.pos[2]-3.5)
    silk = cv2.remap(weave(), 1024+256*u, 1024+256*v, cv2.INTER_LINEAR)
    wall = view.z > d-.15
    # Only the floor light is interrupted. Firelight still reaches the wall from the sides.
    key = np.array([.142, .058, .014], np.float32) * lit
    view.hdr *= np.where(wall, .29*(1 - .94*wings), .83)[..., None]
    # A second pass of reflected gold along the high folds separates the feather tips from the dark pillars.
    silk += .55*np.exp(-((v-.62)**2*2.7 + (np.abs(u)-2.71)**2*.93))
    view.hdr += (silk * wall * (1-.995*wings))[..., None]*key
    # Scattered fountain light in the smoke between her and the screen separates the two silhouettes.
    vapour = np.exp(-((v+2.37-.79*rise)**2*2.2 + u**2*.75))
    view.hdr += (vapour * wall)[..., None] * np.array([.32, .113, .018], np.float32)*lit
    side = np.abs(cv2.Sobel(body, cv2.CV_32F, 1, 0))
    below = np.maximum(0, -cv2.Sobel(body, cv2.CV_32F, 0, 1))
    rim = np.minimum(1, .185*side+.24*below)
    view.hdr *= (1-body)[..., None]
    # Raking light on black silk. Only the sleeve ridges near the two sources catch it.
    tucks = np.sin(18*u+7*np.sin(2*v)+2*np.sin(4*u+v))
    sheen = body * np.minimum(1, np.abs(u)**3) * (.5+.5*tucks)**5
    view.hdr += sheen[..., None]*np.array([.047, .011, .002], np.float32)*lit
    view.hdr += (rim*body*(.17+.38*np.minimum(1, np.abs(u))))[..., None]*np.array([1.5, .63, .12], np.float32)*lit
