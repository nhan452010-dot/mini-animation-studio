"""A single wing above the river. Break up the formation as the volley overtakes it."""
import cv2
import numpy as np

from film import Segments, camera_at, shot
from kits import world
from kits.pyro import api as pyro
from shots.s21.s21_flock import leds, smooth
from shots.s21.s21_quay import plates

S = shot("S21")
LOOK = {**S["look"], "stars": .035, "smokeGain": .55}


def prepare(size, quality):
    plates(size, quality)


def promenade(pair, lights, cam):
    """Keep the silhouettes together. A depth splat alone tears hands away from wrists."""
    first, last = pair
    view = world.slide(first, last, lights, cam, LOOK, own=.45)
    h, w = view.z.shape
    rows = slice(int(.87*h), h)
    y, x = np.mgrid[rows, :w].astype(np.float32)
    ray = cam.forward + ((x+.5-w/2)[..., None]*cam.right - (y+.5-h/2)[..., None]*cam.up)/cam.focal(h)
    water = -cam.pos[2]/np.minimum(-1e-6, ray[..., 2])
    # The front rows share a vertical plane. Map it backwards to the wide end of the push.
    depth = (-397-cam.pos[1])/ray[..., 1]
    u, v, _ = first.cam.project(cam.pos + ray*depth[..., None], (w, h))
    xy = (np.stack((u, v), -1) - .5).astype(np.float32)
    front = world.relit(first, lights, first.cam, LOOK, own=.45)
    mask = (front.z < 40) & (front.wet < .5)
    people = cv2.remap(mask.astype(np.float32), xy, None, cv2.INTER_LINEAR)
    hdr = cv2.remap(front.hdr*mask[..., None], xy, None, cv2.INTER_LINEAR)
    # Reveal water where the crowd used to be. Leave the skyline and its reflection intact.
    holes = (view.z[rows] < 40) | ((view.sky[rows] > .98) & (water < 500))
    view.wet[rows][holes] = 1
    view.z[rows][holes] = water[holes]
    view.hdr[rows][holes] = 0
    view.sky[rows][holes] = 1
    view.wet[rows] *= 1-people
    view.sky[rows] *= 1-people
    view.hdr[rows] = hdr + view.hdr[rows]*(1-people[..., None])
    view.z[rows] = np.where(people > .5, depth, view.z[rows])
    return view


def frame(t, size, quality):
    cam = camera_at(S, t)
    # Let each charge catch over several frames. Otherwise a break can outshine
    # the following frame, even when the rest of the volley is still growing.
    shells, rain = [], []
    for cue in S["pyro"]:
        if cue["kind"] == "fountain":
            # Keep the mouth above the top ray throughout the push.
            rain.append({**cue, "pos": [*cue["pos"][:2], 19], "along": [*cue["along"][:2], 19], "speed": 36, "power": .23})
        else:
            gain = .015 + .985*smooth(0, .15, t-cue["t"])
            shells.append({**cue, "power": cue["power"]*gain})
    cues = shells + rain
    lights = pyro.lights(cues, t)
    drops = pyro.segments(rain, t)
    if len(drops.a):
        # The camera barely moves, but the falling grains cross many pixels.
        drops.one[:] = 2
    sparks = Segments.join([pyro.segments(shells, t), drops])
    view = promenade(plates(size, quality), lights, cam)
    return world.finish({**S, "look": LOOK}, t, cam, view, sparks, lights, pyro.puffs(cues, t), paint=leds(t, S["drones"]))
