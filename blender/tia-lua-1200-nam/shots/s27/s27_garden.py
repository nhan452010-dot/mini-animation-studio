"""Paint small foliage on a garden plate between the actors and the house."""
from functools import lru_cache

import cv2
import numpy as np


@lru_cache(1)
def branches():
    # Local coordinates in metres. The plate is oversampled for small, bright petals.
    scale = 400
    plate = np.zeros((1160, 3200, 4), np.float32)
    rng = np.random.default_rng(427)
    pixel = lambda p: (int(1600+p[0]*scale), int(1060-p[1]*scale))

    def leaf(p, radii, angle, colour):
        axes = tuple(max(1, round(scale*r)) for r in radii)
        cv2.ellipse(plate, pixel(p), axes, angle, 0, 360, (*colour, 1.), -1)

    def twig(a, b, r):
        cv2.line(plate, pixel(a), pixel(b), (.012, .004, .001, 1), max(1, int(scale*r)))

    bark = [.005, .0024, .0007]
    # Kumquat, fruit at the tips of the outward branches.
    leaf([1.22, .21], [.26, .21], 0, [.093, .011, .003])
    leaf([1.22, .35], [.29, .055], 0, [.18, .026, .005])
    leaf([1.22, .38], [.267, .03], 0, bark)
    twig([1.22, .38], [1.3, 1.42], .046)
    fruit = []
    for _ in range(135):
        u = rng.random()
        x = 1.22 + .09*u
        p = np.array([x, .6+u*1.03])
        q = p + [rng.uniform(-1, 1) * (.56-.39*u), rng.uniform(.05,.24)]
        twig(p, q, .009)
        for _ in range(21):
            e = q + rng.normal(0, .065, 2)
            energy = .14+rng.random()**3*2
            leaf(e, [.056, .015], rng.uniform(0,180), np.array([.015, .052, .005])*energy)
        if rng.random() < .58:
            fruit.append(q)
    for p in fruit:
        r = rng.uniform(.027,.045)
        energy = rng.uniform(.19, 1.25)
        leaf(p, [r, r], 0, np.array([.33,.064,.001])*energy)
        leaf(p + [-.004,.009], [.87*r, .7*r], 0, np.array([.96,.27,.004])*energy)
        leaf(p + [-.012,.022], [.28*r, .17*r], -31, [1.4,.77,.13])

    # Twigs of yellow mai, each flower has five petals around a darker cup.
    for i in range(13):
        a = np.array([-3.6, .08])
        b = np.array([rng.uniform(-2.9, -.94), rng.uniform(.92,2.25)])
        for j in range(8):
            dest = a + (b-a)/(8-j) + rng.normal(0, .06, 2)
            twig(a, dest, .048*(1-j/9))
            a = dest
            if j < 3:
                continue
            direction = rng.uniform(-.4, 1.4)
            q = a + .19*np.array([np.cos(direction), np.sin(direction)])
            twig(a, q, .009)
            for _ in range(rng.integers(2,6)):
                p = q + rng.normal(0, .052, 2)
                twig(q, p, .004)
                r = rng.uniform(.012, .026)
                angle = rng.random()
                bright = rng.uniform(.19, 1.6)
                for phi in angle + np.arange(5)*np.pi*.4:
                    pos = p + r*np.array([np.cos(phi), np.sin(phi)])
                    leaf(pos, [r, r*.75], -np.degrees(phi), np.array([.94,.58,.012])*bright)
                leaf(p, [.48*r, .48*r], 0, [.85,.2,.004])

    # A slack cable with glass bulbs, lit even after the wire goes dark.
    old = None
    for x in np.linspace(-4, 4, 33):
        p = np.array([x, 1.87+.039*x*x + .075*np.sin(x*2.6)])
        if old is not None:
            twig(old, p, .006)
        old = p
        base = p - [0, rng.uniform(.02, .09)]
        twig(p, base, .009)
        leaf(base, [.014, .023], 0, np.array([13., 6., 1.75])*rng.uniform(.65, 1.32))
    return plate


def decorate(hdr, z, cam, size):
    source = branches()
    corners = [[-4, 5.6, 2.65], [4, 5.6, 2.65], [4, 5.6, -.25], [-4, 5.6, -.25]]
    x, y, d = cam.project(corners, size)
    src = np.float32([[0,0], [3200,0], [3200,1160], [0,1160]])
    matrix = cv2.getPerspectiveTransform(src, np.float32(np.column_stack((x, y))))
    layer = cv2.warpPerspective(source, matrix, size)
    hdr *= 1-layer[..., 3:]
    hdr += layer[..., :3]
    z[layer[..., 3] > .5] = d.mean()
