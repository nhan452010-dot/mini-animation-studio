"""Four costumes, one stretch of riverbank. Only the lower strip needs tracing."""
from functools import lru_cache

import cv2
import numpy as np

from film import camera_at, shot
from film.camera import Camera
from kits import world
from kits.world import people

S = shot("S10")
DRESS = (("official", "lady", "watch3"), ("cap", "hood", "gown"), ("tricorn", "gown"), ("top", "bonnet"))


def bank(era):
    def build(scene):
        cast = people.figures(DRESS[era])
        # Stepped ground at the sides leaves open water between the groups.
        for i, (x, y, z, yaw) in enumerate([
            (-1.89, 2.76, .82, -18), (-1.32, 3.31, .57, 5), (-.88, 4.48, .46, -22), (-.37, 5.16, .22, 3),
            (1.89, 2.88, .80, 16), (1.31, 3.68, .61, -7), (.9, 4.21, .44, 25), (.44, 5.34, .21, 9)
        ]):
            people.crowd(f"watcher{i}", [cast[i % len(cast)]], [(x, y+eye[1], z)], yaw, seed=10+i)
        rng = np.random.default_rng(15)
        row = [(x, eye[1]+rng.uniform(7, 11), rng.uniform(.06, .3)) for x in np.arange(-9, 9, .53) if abs(x) > 1.7]
        people.crowd("far", cast, row, rng.uniform(-30, 30, len(row)))
    return build


eye = camera_at(S, S["t0"]).pos


@lru_cache(1)
def lights():
    return world.lamps(S["pyro"], S["t0"], S["t1"], 5)


@lru_cache(2)
def plates(era, size, quality):
    w, h = size
    cam = camera_at(S, (S["t0"] + S["t1"])/2)
    strip = (w, round(h*.46))
    vfov = np.degrees(2*np.arctan(strip[1]/(2*cam.focal(h))))
    c = Camera.looking(cam.pos, cam.pos + [0, 1, .035], vfov)
    return world.plates(f"s10-{era}", bank(era), c, strip, lights(), spp={"look": 24, "draft": 48, "final": 128}[quality])


def spectators(t, size, quality, cam, lamps):
    era = sum(t >= key for key in S["crowds"])
    p = plates(era, size, quality)
    view = world.relit(p, lamps, p.cam, S["look"])
    # Inverse projection onto the near row. The crowd fills only the lower
    # part of the gate; the sky above stays transparent.
    w, h = size
    y, x = np.indices((h, w), np.float32)
    u, v = (x-w/2)/cam.focal(h), (h/2-y)/cam.focal(h)
    dy = cam.forward[1] + v*cam.up[1]
    dz = cam.forward[2] + v*cam.up[2] + dy*(cam.pos[2]-p.cam.pos[2])/3.9
    scale = p.cam.focal(len(view.z))/(dy*p.cam.forward[1] + dz*p.cam.forward[2])
    ax = (w/2+u*scale).astype(np.float32)
    ay = (len(view.z)/2-(dy*p.cam.up[1]+dz*p.cam.up[2])*scale).astype(np.float32)
    def warp(a, fill=0, mode=cv2.INTER_LINEAR):
        return cv2.remap(a, ax, ay, mode, borderValue=fill)
    sky = warp(view.sky, 1)
    return world.View(warp(view.hdr), warp(view.z, np.inf, cv2.INTER_NEAREST), sky, np.zeros_like(sky))
