"""The bank under the great willow. The distant shore only turns in the lens."""
from functools import lru_cache

import cv2
import numpy as np

from film import Light, Segments, camera_at, shot
from film.camera import Camera
from kits import world
from kits.pyro import api as pyro
from kits.world import valley
from s18_bank import build, lamps as hanging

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


def spill(lights, eye):
    """Collapse the rods of each colour to broad sources. Preserve irradiance at the bank."""
    groups = [[] for _ in range(6)]
    for li in lights:
        d = li.pos-eye
        group = np.searchsorted([-1, -.45, 0, .45, 1], d[0]/max(d[1], 1))
        groups[group].append((d, li.rgb/(d@d + li.size**2)))
    for group in groups:
        if not group:
            continue
        d, flux = map(np.array, zip(*group))
        centre = np.average(d, axis=0, weights=flux.sum(1))
        rgb = flux.sum(0)
        # A broad sky lights the upper planes of the heads. Retain the differences between its two sides.
        hue = rgb / rgb.max()
        yield Light(eye + centre, .4 * rgb * hue**2 * (centre@centre + 100**2), 100.)


def glitter(view, cam, lights, t):
    """Long glancing reflections. Integrate the broad sky across short, wind-driven facets."""
    h, w = view.z.shape
    y, x = np.where(view.wet > .01)
    u = (x + .5 - .5*w)/cam.focal(h)
    v = (.5*h - y - .5)/cam.focal(h)
    ray = cam.forward + u[:, None]*cam.right + v[:, None]*cam.up
    xy = cam.pos[:2] - cam.pos[2]*ray[:, :2]/np.minimum(ray[:, 2:], -.002)
    a, b = xy.T
    # Distant facets merge into the broad reflection instead of making a moiré pattern.
    phase = 1.2*np.sin(a*.33+b*.8) + .43*np.cos(a*1.37-b*.3)
    slope = np.sin(a*.67 + b*2 - 3*t + phase) + .7*np.sin(b*5 - a*.83 + 4*t) + .35*np.sin(b*11 + 2*a + 7*t)
    slope *= np.clip(45/np.maximum(1, b-cam.pos[1]), .24, 1)
    angle = np.arctan2(ray[:, 0], ray[:, 1]) + .046*slope
    shine = np.zeros((len(x), 3))
    for li in lights:
        d = li.pos-cam.pos
        diff = angle - np.arctan2(d[0], d[1])
        shine += np.exp(-32*diff**2)[:, None] * li.rgb / (d@d + li.size**2)
    view.hdr[y, x] += view.wet[y, x, None] * (.08 + 1.65*np.maximum(.48*slope, 0)**4)[:, None] * shine
    view.sky[y, x] *= 1 - view.wet[y, x]
    view.wet.fill(0)


def frame(t, size, quality):
    cam = camera_at(S, t)
    lights = pyro.lights(S["pyro"], t)
    plate = shore()
    far = [Light(li.pos + OFFSET, li.rgb, li.size) for li in lights]
    view = turn(world.relit(plate, far, plate.cam, S["look"], own=1.6), plate.cam, cam, size)
    view.hdr *= .32
    lighting = list(spill(lights, cam.pos))
    # The shore plate includes square festival floats. The near stretch is open water:
    # continue the river there and retain only floats small enough to read in silhouette.
    lower = np.arange(size[1])[:, None] - size[1]/2 + .5
    right = np.arange(size[0]) - size[0]/2 + .5
    dz = cam.forward[2] + (cam.right[2]*right - cam.up[2]*lower)/cam.focal(size[1])
    near = dz < -.022
    view.z[near] = -plate.cam.pos[2]/dz[near]
    view.hdr[near] = [.003, .004, .009]
    view.wet[near] = 1
    glitter(view, cam, lighting, t)
    h = round(size[1]*.43)
    low = Camera.looking(cam.pos, cam.pos + [0, 100, 15], 40)
    front = world.traced("bank", build, low, (5*h, h), lighting + hanging(t), S["look"], t, spp={"look": 6, "draft": 10, "final": 20}[quality])
    view = world.over(turn(front, low, cam, size), view)
    lamps = valley.lanterns(t, 1.4)
    lamps.a = lamps.a - OFFSET
    lamps.b = lamps.b - OFFSET
    lamps.rgb *= np.clip((lamps.a[:, 1:2]+70)/150, 0, 1)
    fire = Segments.join([pyro.segments(S["pyro"], t, 1/45), lamps])
    return world.finish(S, t, cam, view, fire, lights, pyro.puffs(S["pyro"], t))
