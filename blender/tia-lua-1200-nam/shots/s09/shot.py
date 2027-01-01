"""Through a print on the engraver's bench, from Rome to Green Park."""
from functools import lru_cache

import cv2
import numpy as np

from film import camera_at, shot
from kits import world
from kits.pyro import api as pyro
from shots.s09.s09_intaglio import SCALE, engrave

S = shot("S09")
JETS = S["pyro"][:2]
FLAME = S["pyro"][-1]


@lru_cache(3)
def prepare(size, quality):
    return [engrave(london) for london in (False, True)]


def bench(cam, size, quality, t):
    w, h = size
    f = float(cam.focal(h))
    u = (np.arange(w, dtype=np.float32) + .5 - w / 2) / f
    v = (h / 2 - .5 - np.arange(h, dtype=np.float32)[:, None]) / f
    dx, dy, dz = [float(a) * u + float(b) * v + float(c) for a, b, c in zip(cam.right, cam.up, cam.forward)]
    z = -float(cam.pos[2]) / dz
    x, y = float(cam.pos[0]) + dx * z, float(cam.pos[1]) + dy * z
    empty = np.zeros_like(z)
    paper = (abs(x) < .31) & ((abs(y + .42) < .43) | (abs(y - .52) < .43))
    ink = empty.copy()
    for cy, drawing in zip((-.42, .52), prepare(size, quality)):
        ink += cv2.remap(drawing, (.31 + x) * (1000 * SCALE), (.43 + cy - y) * (1000 * SCALE), cv2.INTER_LINEAR) / 255
    alb = np.where(paper, .72 - .69 * ink, .05)
    hdr = alb[..., None] * np.array([.31, .19, .09], np.float32)
    return world.View(hdr, z, empty, empty)


def frame(t, size, quality):
    cam = camera_at(S, t)
    view = bench(cam, size, quality, t)
    fire = pyro.segments(JETS, t)
    fire.one = np.ones(len(fire.a), np.uint8)
    return world.finish(S, t, cam, view, fire, pyro.lights(JETS, t))
