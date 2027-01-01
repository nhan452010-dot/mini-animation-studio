"""Slide the glass plate through the focal plane and integrate the shutter."""
import cv2
import numpy as np

from film import Camera
from kits import world
from kits.pyro.flight import smooth
from shots.s11.s11_glass import TIP, build


def internal_reflection(rod):
    """Light entering at the hot end travels down the glass. The two rims leak most of it."""
    a = 1-rod.sky
    x = np.arange(a.shape[1], dtype=np.float32)
    x = (x-a.shape[1]/2)/rod.cam.focal(len(a))*.5
    edge = cv2.Sobel(a, cv2.CV_32F, 0, 1, ksize=3)*.25
    leakage = np.abs(edge)*(.55-.37*np.sign(edge)) + .023
    leakage *= .78 + .21*np.cos(x*65) + .31*np.exp(-((x-.062)/.009)**2)
    guided = a*leakage*(.15*np.exp(-np.maximum(0, x)*13))
    rod.lit[0] += guided[..., None]


def plate(size, samples, cam, lamp):
    w, h = size
    band = 2*int(h*.32)
    angle = np.degrees(2*np.arctan(.5*band / cam.focal(h)))
    crop = Camera(cam.pos, cam.right, cam.up, cam.forward, angle)
    rod = world.plates("s11-rod", build, crop, (w, band), [lamp], heart=(0, 0, 0), spp=samples, shine=True)
    internal_reflection(rod)
    return rod


def offset(t, hits):
    # Ease the first entry in from outside the frame, then pause before each test.
    retreat = min(smooth(0, .3, abs(t-s)) for s in hits) if t < hits[-1] else 0
    return .075*retreat + .14*smooth(.30, .62, hits[0]-t)


def lay(view, cam, size, source, lights, look, t, hits):
    if t < hits[0] - .62:
        return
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
    # Crop to the swept rectangle, even at full resolution.
    left, top, bottom = w//2, int(.13*h), int(.61*h)
    layer = np.zeros((bottom-top, w-left, 4), np.float32)
    for dx in np.linspace(*offsets, steps):
        matrix = np.array([[zoom, 0, (1-zoom)*w/2 + scale*dx - left], [0, zoom, (h-zoom*len(image))/2 - scale*dx*.267 - top]])
        layer += cv2.warpAffine(image, matrix, (w-left, bottom-top))
    layer /= steps
    region = np.s_[top:bottom, left:]
    view.hdr[region] *= 1 - layer[..., 3:]
    view.hdr[region] += layer[..., :3]
    view.z[region][layer[..., 3] > .04] = cam.view(TIP)[2]
