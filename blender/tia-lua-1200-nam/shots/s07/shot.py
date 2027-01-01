"""Under the seat. Four light passes on lacquer, a moving shadow on silk."""
from functools import lru_cache

import cv2
import numpy as np

from film import Camera, Frame, Light, Segments, camera_at, sample, shot
from kits import world
from kits.pyro import api as pyro
from s07_fire import filings
from s07_silk import gild
from s07_hall import SCREEN, empress, stage

S = shot("S07")
FUSE, BURST, LEFT, RIGHT = S["pyro"]
DARK, FLASH, RISE = [e["t"] for e in S["events"]]
LAMP = np.array([0., -1.98, .22])
PLACES = [Light(np.array(c["pos"]) + [0, 0, h], np.ones(3), r) for c, h, r in ((BURST, 0, .16), (LEFT, .89, .55), (RIGHT, .89, .55))]
PLACES.append(Light(LAMP, np.ones(3), .055))
POSES = [empress(r, u) for r, u in [(0., 0.), (.13, .04), (.69, .28), (1., .66), (1., 1.)]]
GOLD = np.array([1., .48, .135])


@lru_cache(1)
def prepare(size, quality):
    c = camera_at(S, S["t0"])
    cam = Camera.looking(c.pos, (0, 0, 1.83), c.vfov * 1.28)
    return world.plates("s07", stage, cam, size, PLACES, heart=(0, 0, .6), shine=True, spp={"look": 12, "draft": 24, "final": 48}[quality])


def masks(cam, size, t):
    k = float(sample([RISE - .15, RISE, RISE + .28, RISE + .53, RISE + .8], np.arange(5), t))
    i = min(3, int(k))
    shape = [a + (b - a) * (k - i) for a, b in zip(POSES[i], POSES[i + 1])]
    # Silk unfurls from the raised wrists and curls back at the tips. The top layer leads.
    for j, panel in enumerate(p for p in shape if len(p) == 76):
        level = (j % 7)/6
        u = np.r_[np.linspace(0, 1, 38), np.linspace(1, 0, 38)]
        shoulder = np.exp(-((u-.08)/.17)**2)
        panel[:, 2] += .16*shoulder*(1-k/4) + k/4*(.105*u**3 - .105*np.sin(np.pi*u) + .048*np.sin(8*u+level*3)*u)
        panel[:, 2] += (k/4)**3 * (.082-.26*level)*u**4
        panel[:, 0] *= 1 + .08*np.sin(11*level)*u**4*k/4
    def mask(shadow):
        result = np.zeros(size[::-1], np.uint8)
        for p in shape:
            if shadow:
                p = LAMP + (p - LAMP) * (SCREEN - LAMP[1]) / (p[:, 1:2] - LAMP[1])
            xy = np.stack(cam.project(p, size)[:2], -1)
            cv2.fillPoly(result, [np.rint(xy * 16).astype(np.int32)], 255, cv2.LINE_AA, shift=4)
        return result.astype(np.float32) / 255
    return mask(False), cv2.GaussianBlur(mask(True), (0, 0), size[1] / 340)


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
    body, wings = masks(cam, size, now)
    gild(view, cam, SCREEN, body, wings, lit, np.clip((t - RISE + .15) * 1.5, 0, 1))
    view.z[body > .5] = -cam.pos[1] - .4
    fire = pyro.segments(S["pyro"], t, .008)
    fire.one = np.full(len(fire.r), 2, np.uint8)
    if t < FLASH:
        # A tapering trail on the floor, ending under the front rail.
        fire.rgb *= .07 * np.clip((DARK - t) * 12, 0, 1)
        fire.a[:, 2] *= .52
        fire.b[:, 2] *= .52
        fire.r *= .42
    else:
        fire = Segments.join([fire, filings(LEFT, t, cam.pos, .006), filings(RIGHT, t, cam.pos, .006)])
    return world.finish(S, t, cam, view, fire, lights, pyro.puffs(S["pyro"], t), own_spark=DARK-.035 < t < FLASH)
