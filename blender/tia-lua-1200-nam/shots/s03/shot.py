"""S03. Two exposures of a workshop caught between the pressure waves."""
from functools import lru_cache

import numpy as np

from film import Camera, Light, camera_at, shot
from kits import world
from kits.pyro import api as pyro
from shots.s03 import s03_workshop as workshop

S = shot("S03")
BANG, ROOF, *REST = S["pyro"]
LAMPS = [Light(np.array(p), np.ones(3), r) for p, r in [
    ((0, -2.65, 1.5), .85), ((-2, -2.39, 1.6), .65), ((2, -2.39, 1.6), .65), ((-.6, 0, 5), 2), ((0, 0, 1.8), 1)]]


@lru_cache(maxsize=2)
def plate(size, quality, opened):
    cam = camera_at(S, S["t0"], jolt=-1)
    return world.plates("kiln" + str(opened), workshop.broken if opened else workshop.whole, cam, size, LAMPS,
                        key=S["look"]["key"]["dir"], spp={"look": 12, "draft": 24, "final": 48}[quality])


def prepare(size, quality):
    for opened in (False, True):
        plate(size, quality, opened)


def frame(t, size, quality):
    cam = camera_at(S, t)
    p = plate(size, quality, t >= ROOF["t"])
    angle = 2 * np.degrees(np.arctan(np.tan(np.radians(cam.vfov / 2)) * cam.pos[1] / p.cam.pos[1]))
    cam = Camera(p.cam.pos, cam.right, cam.up, cam.forward, angle)
    lights = [Light(li.pos, np.array([1, .31, .055]) * k, li.size) for li, k in zip(LAMPS, [14, 6, 6, 110, 65])]
    view = world.relit(p, lights, cam, S["look"])
    return world.finish(S, t, cam, view, pyro.segments([BANG, ROOF], t), lights)
