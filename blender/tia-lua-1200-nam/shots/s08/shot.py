"""The Girandola. Five pools of light sweep the town as the rockets rise."""
from functools import lru_cache

import numpy as np

from film import Light, camera_at, shot
from kits import world
from kits.pyro import api as pyro
from shots.s08.rome import build

S = shot("S08")
FAN, *JETS = S["pyro"]
SAMPLES = {"look": 24, "draft": 48, "final": 128}


@lru_cache(3)
def prepare(size, quality):
    lamps = [Light(np.array(p, float), np.ones(3), r) for p, r in (
        ((-65, -64, 35), 19), ((6, -55, 51), 14), ((84, -58, 33), 19), ((6, -42, 103), 32), ((-67, -118, 26), 14))]
    return world.plates("s08", build, camera_at(S, S["t0"]), size, lamps, heart=(6, -45, 14), spp=SAMPLES[quality])


def frame(t, size, quality):
    cam = camera_at(S, t)
    lights = pyro.lights(S["pyro"], t)
    view = world.relit(prepare(size, quality), lights, cam, S["look"])
    return world.finish(S, t, cam, view, pyro.segments(S["pyro"], t), lights)
