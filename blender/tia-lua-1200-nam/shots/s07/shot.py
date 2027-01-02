"""Under the seat. Four light passes on lacquer, a moving shadow on silk."""
from functools import lru_cache

import cv2
import numpy as np

from film import Camera, Frame, Light, Segments, camera_at, shot
from kits import world
from kits.pyro import api as pyro
from shots.s06.s06_trace import render
from s07_gown import empress
from s07_fire import break_charge, filings, rising_spark
from s07_silk import gild
from s07_hall import SCREEN, stage

S = shot("S07")
FUSE, BURST, LEFT, RIGHT = S["pyro"]
DARK, FLASH, RISE = [e["t"] for e in S["events"]]
LAMP = np.array([0., -1.98, .22])
PLACES = [Light(np.array(c["pos"]) + [0, 0, h], np.ones(3), r) for c, h, r in ((BURST, 0, .16), (LEFT, .89, .55), (RIGHT, .89, .55))]
PLACES.append(Light(LAMP, np.ones(3), .055))
GOLD = np.array([1., .48, .135])


@lru_cache(1)
def prepare(size, quality):
    c = camera_at(S, S["t0"])
    cam = Camera.looking(c.pos, (0, 0, 1.83), c.vfov * 1.28)
    return world.plates("s07", stage, cam, size, PLACES, heart=(0, 0, .6), shine=True, spp={"look": 12, "draft": 24, "final": 48}[quality])


def frame(t, size, quality):
    now = DARK if DARK <= t < FLASH else t
    cam = camera_at(S, now)
    p = prepare(size, quality)
    # Match the push at the screen, where the projection has to stay registered.
    zoom = (SCREEN - cam.pos[1]) / (SCREEN - p.cam.pos[1])
    lens = Camera(p.cam.pos, cam.right, cam.up, cam.forward, np.degrees(2 * np.arctan(zoom * np.tan(np.radians(cam.vfov) / 2))))
    age = t - FLASH
    burst = max(0, 1 - abs(age) / BURST["flash"]) ** 2
    lit = np.clip(age * 5, 0, 1) * (.96 + .04*np.sin(23*age))
    power = [burst * 2, lit * .33, lit * .33, lit * 6.8]
    if t < FLASH:
        power = [.00002 + .025 * np.clip((DARK - t) * 10, 0, 1), 0, 0, .006]
    lights = [Light(li.pos, GOLD * v, li.size) for li, v in zip(PLACES, power)]
    view = world.relit(p, lights, lens, S["look"])
    if DARK <= t < FLASH:
        # Only the gold inlay catches room light during the hold.
        edge = np.zeros_like(view.z)
        for z in (.34, .438):
            xy = cam.project([[-.84, -.46, z], [.84, -.46, z]], size)
            a, b = np.rint(np.stack(xy[:2], -1)).astype(int)
            cv2.line(edge, a, b, 1, max(1, round(size[1]*.0035)))
        return Frame(edge[..., None]*np.array([.0048, .0036, .0017], np.float32), view.z)
    samples = {"look": 4, "draft": 8, "final": 16}[quality]
    silk, depth, body, shadow = render(empress(now, RISE), size, cam, samples, lights, SCREEN)
    wings = cv2.GaussianBlur(shadow, (0, 0), size[1]/340)
    gild(view, cam, SCREEN, wings, lit, np.clip((t - RISE + .15) * 1.5, 0, 1))
    view.hdr *= (1-body)[..., None]
    view.hdr += silk
    view.z = np.minimum(view.z, depth)
    fire = Segments.join([pyro.segments([FUSE, LEFT, RIGHT], t, .008), break_charge(BURST, t, cam.pos, .008)])
    fire.one = np.full(len(fire.r), 2, np.uint8)
    if t < FLASH:
        # A tapering trail on the floor, ending under the front rail.
        fire.rgb *= .07 * np.clip((DARK - t) * 12, 0, 1)
        fire.a[:, 2] *= .52
        fire.b[:, 2] *= .52
        fire.r *= .42
    else:
        fire = Segments.join([fire, rising_spark(S, t, cam, view), filings(LEFT, t, cam.pos, .006), filings(RIGHT, t, cam.pos, .006)])
    return world.finish(S, t, cam, view, fire, lights, pyro.puffs(S["pyro"], t), own_spark=t > DARK-.035)
