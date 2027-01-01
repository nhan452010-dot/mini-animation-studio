"""S11. The first three pure colours in the film."""
from functools import lru_cache

import numpy as np

from film import Light, camera_at, shot
from kits import world
from kits.pyro.palette import colour
from shots.s11 import s11_bench as bench

S = shot("S11")
FLAMES = [c for c in S["pyro"] if c["kind"] == "flame"]
BLASTS = [c for c in S["pyro"] if c["kind"] == "blast"]
LAMP = Light(np.array(BLASTS[0]["pos"]), np.ones(3), .014)
SAMPLES = {"look": 24, "draft": 48, "final": 128}


@lru_cache(1)
def prepare(size, quality):
    return world.plates("s11", bench.build, camera_at(S, S["t0"]), size, [LAMP], heart=(0, 0, 0), spp=SAMPLES[quality], shine=True)


def frame(t, size, quality):
    cam = camera_at(S, t)
    cue = next((c for c in FLAMES if c["t"] <= t < c["t1"]), None)
    lights = []
    if cue:
        hue = colour(cue.get("colour", "amber"))
        gain = min(1, (t - cue["t"]) / cue["grow"]) if "grow" in cue else 1
        lights.append(Light(LAMP.pos, hue * cue["power"] * .22 * gain, LAMP.size))
    view = world.relit(prepare(size, quality), lights, cam, S["look"])
    if cue:
        x, y, depth = cam.project(cue["pos"], size)
        v, u = np.ogrid[:size[1], :size[0]]
        scale = cam.focal(size[1]) / depth
        h = (y - v) / (scale * cue["height"] * max(.01, gain))
        r = (u - x) / (scale * cue["width"])
        mask = np.maximum(0, 1 - 4 * (h - .5)**2 - 5 * r**2)
        view.hdr += mask[..., None] * hue * 4
        view.z[mask > 0] = depth
    return world.finish(S, t, cam, view, lights=lights)
