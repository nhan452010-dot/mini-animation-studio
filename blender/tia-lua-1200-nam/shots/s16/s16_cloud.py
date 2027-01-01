"""A moving light crossing three thin decks. March through the upper crowns in world space."""
from functools import lru_cache

import cv2
import numba as nb
import numpy as np


@lru_cache(1)
def field():
    """Tileable turbulence, including fine scallops on the sunward edges."""
    rng = np.random.default_rng(674)
    n = 1024
    y, x = np.mgrid[:n, :n].astype(np.float32)
    a = np.zeros_like(x)
    for j in range(8):
        k = 5*2**j
        q = rng.standard_normal((k, k), dtype=np.float32)
        b = cv2.remap(q, x*(k/n), y*(k/n), cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP)
        a += (.57**j)*(b if j == 0 else .86 - abs(b))
    return (a - a.mean())/a.std()


@nb.njit(cache=True)
def noise(grid, x, y):
    i, j = int(np.floor(x)), int(np.floor(y))
    u, v = x-i, y-j
    return ((1-v)*((1-u)*grid[j&1023, i&1023] + u*grid[j&1023, (i+1)&1023])
            + v*((1-u)*grid[(j+1)&1023, i&1023] + u*grid[(j+1)&1023, (i+1)&1023]))


@nb.njit(cache=True)
def crowns(grid, eye, rays, t):
    """Optical depth along each ray. Shadow probes point towards the moon."""
    h, w = rays.shape[:2]
    img = np.zeros((h, w, 4), np.float32)
    for i in range(h):
        for j in range(w):
            x, y, z = rays[i, j]
            # Upward rays can still hit the crest while we are inside the top layer.
            if z > .12 and eye[2] > 515:
                continue
            fall = max(.012, -z)
            step = 2.1/(.28+fall)
            r = max(.4, (eye[2]-515)/fall)
            alpha = light = 0.
            for _ in range(55):
                if r > 3900 or alpha > .988:
                    break
                u = (eye[0] + r*x - 1.3*(t-60))*1.56 + 750
                v = (eye[1] + r*y)*1.56 + 250
                height = eye[2]+r*z
                top = 481 + 11*noise(grid, u, v)
                gap = height-top
                if gap < 4:
                    density = min(1., (4-gap)*.11)
                    shadow = 481 + 11*noise(grid, u-.45, v+16) - height-5
                    shadow2 = 481 + 11*noise(grid, u-.09, v+3) - height-1
                    shine = .11 + .89/(1+np.exp(.31*shadow))/(1+np.exp(.8*shadow2))
                    take = (1-alpha)*density
                    light += take*shine*(1+.45*noise(grid, 4*u, 4*v))
                    alpha += take
                r += max(step, .55*gap/(fall+.38))
            glow = max(0., light)*(.34 + 1.15*max(0., y)**6)
            img[i, j, 0] = .015 + .41*glow
            img[i, j, 1] = .022 + .56*glow
            img[i, j, 2] = .048 + .91*glow
            img[i, j, 3] = alpha
    return img


def cloud(cam, d, t):
    h, w = d.shape[:2]
    # Sample the volume on a regular grid; leave the grains and the paper at lens resolution.
    small = cv2.resize(d, (w//2, h//2), interpolation=cv2.INTER_AREA)
    volume = cv2.resize(crowns(field(), cam.pos, small, t), (w, h), interpolation=cv2.INTER_CUBIC)
    return np.maximum(volume[..., :3], 0), np.clip(volume[..., 3], 0, 1)


def crossing(view, cam, d):
    """Integrate three thin sheets around a widening hole. Light falls with distance from the tail."""
    for i, level in enumerate((432., 459., 486.)):
        dz = cam.pos[2]-level
        if abs(dz) >= 24:
            continue
        # Sample the wall of vapour several metres down each ray. A zero
        # thickness plane would light the entire lens identically at dz=0.
        x, y = d@cam.right, d@cam.up
        span = 485 - dz*8
        u = (span*x + 72*i + 317).astype(np.float32)
        v = (span*y + 8*dz + 327*i).astype(np.float32)
        turbulence = cv2.remap(field(), u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        radius = np.hypot(x, y) + .055*turbulence
        edge = np.clip((radius - .24 - .009*dz)*6, 0, 1)
        through = np.exp(-.5*(dz/6.5)**2)
        strength = through*(.018 + edge**2)*np.clip(.59+.43*turbulence, .025, 1.6)**2
        view.hdr += strength[..., None]*np.array([1.85, .72, .12])
