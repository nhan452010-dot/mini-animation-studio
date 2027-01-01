"""S05. Retreat over the fuse and dive through the last ring of paper."""

import numpy as np

from film import Camera, camera_at, shot, spark_at
from kits import world
from kits.look import api as look
from kits.look.sweep import sweep
from film import Segments, lens_at
from shots.s05 import s05_fuse as fuse, s05_lane

S = shot("S05")
CUE = S["pyro"][0]


def prepare(size, quality):
    s05_lane.traced(camera_at(S, S["t0"]), size, [])


def frame(t, size, quality):
    cam = camera_at(S, t)

    def lens(dt):
        c = camera_at(S, np.clip(t + dt, S["t0"], S["t1"]), jolt=t)
        return Camera(c.pos, c.right, c.up, c.forward, cam.vfov)

    head = spark_at(S, t)
    lights = fuse.light(CUE, t, head)
    view = s05_lane.traced(cam, size, lights)
    fuse.wrappers(CUE, t, cam, size, view, lights)
    fire = fuse.shower(CUE, t, cam, head)
    frame = world.finish(S, t, cam, view, None, lights, fuse.smoke(CUE, t), own_spark=True, move=(lens(-1 / 120), lens(1 / 120)))
    # A coal flashes for a fraction of the shutter. Let the gates sweep past it.
    point = head["pos"][None]
    core = Segments(point, point, np.array([[0.045, 0.029, 0.014]]), np.array([head["r"] * 0.29]), np.ones(1, np.uint8))
    fire = sweep(Segments.join([fire, core]), cam, lens(-0.0012), lens(0.0012), size)
    look.sparks(frame.hdr, frame.z, cam, fire, lens=lens_at(S, t))
    return frame
