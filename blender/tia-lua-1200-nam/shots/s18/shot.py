"""The bank under the great willow. The distant shore only turns in the lens."""
from functools import lru_cache

import cv2
import numpy as np

from film import Light, Segments, camera_at, shot
from film.camera import Camera
from kits import world
from kits.pyro import api as pyro
from kits.world import valley
from s18_bank import build

S = shot("S18")
# Local coordinates at the water's edge. Keep the far shore fixed during the six metre dolly.
OFFSET = np.array([0., valley.river_y(0.)[0] + 320, 3.])


@lru_cache(1)
def shore():
    eye = OFFSET + [0, -299, 2]
    cam = Camera.looking(eye, eye + [0, 100, 9], 31)
    lamp = Light(OFFSET + [0, 0, 540], np.ones(3), 190)
    return world.plates("valley", valley.build, cam, (2048, 400), [lamp], heart=(0, -700, 0), spp=16)


def prepare(size, quality):
    shore()


def turn(view, src, cam, size):
    """Reproject a strip along the horizon. No resampling of the fire."""
    def projection(c, w, h):
        f = c.focal(h)
        return np.array([[f, 0, w/2-.5], [0, f, h/2-.5], [0, 0, 1]]) @ np.stack((c.right, -c.up, c.forward))

    m = projection(cam, *size) @ np.linalg.inv(projection(src, *view.z.shape[::-1]))
    def warp(x, bg=0, flags=cv2.INTER_LINEAR):
        return cv2.warpPerspective(x, m, size, flags=flags, borderValue=bg)

    return world.View(warp(view.hdr), warp(view.z, np.inf, cv2.INTER_NEAREST), warp(view.sky, 1), warp(view.wet))


def frame(t, size, quality):
    cam = camera_at(S, t)
    lights = pyro.lights(S["pyro"], t)
    plate = shore()
    far = [Light(li.pos + OFFSET, li.rgb, li.size) for li in lights]
    view = turn(world.relit(plate, far, plate.cam, S["look"], own=1.8), plate.cam, cam, size)
    h = round(size[1]*.43)
    low = Camera.looking(cam.pos, cam.pos + [0, 100, 15], 40)
    front = world.traced("bank", build, low, (5*h, h), lights, S["look"], t, spp={"look": 6, "draft": 10, "final": 20}[quality])
    view = world.over(turn(front, low, cam, size), view)
    lamps = valley.lanterns(t)
    lamps.a = lamps.a - OFFSET
    lamps.b = lamps.b - OFFSET
    fire = Segments.join([pyro.segments(S["pyro"], t, 1/45), lamps])
    return world.finish(S, t, cam, view, fire, lights, pyro.puffs(S["pyro"], t))
