"""Eight white light passes on the spectators, seen from chest height."""
from functools import lru_cache

import numpy as np

from film import camera_at, shot
from kits import world
from kits.world import people

S = shot("S12")


def build(scene):
    names = ["top", "bonnet", "cheer", "point", "wide", "clap", "child", "top"]
    cast = people.figures(names)
    # Leave a valley between the raised hands for the last flower.
    for i, (x, y, z, yaw) in enumerate([
        (-1.05, 1.02, 0, -19), (1.11, 1.08, 0, 23), (-1.62, 2.27, 0, -12), (1.57, 2.14, 0, 18),
        (.36, 2.58, .08, 7), (-.56, 2.08, 0, -15), (2.46, 1.94, 1.12, 26), (2.46, 1.96, 0, 16)
    ]):
        people.crowd(names[i], [cast[i]], [(x, y, z)], yaw, seed=i+7)
    rng = np.random.default_rng(42)
    row = [(x, rng.uniform(3, 4.4), rng.uniform(.05, .27)) for x in np.arange(-5, 5, .56)]
    people.crowd("bank", cast[:6], row, rng.uniform(-25, 25, len(row)))


@lru_cache(1)
def plates(size, quality):
    lamps = world.lamps(S["pyro"], S["t0"], S["t1"], 8)
    return world.plates("s12", build, camera_at(S, S["t0"]), size, lamps, spp={"look": 24, "draft": 48, "final": 128}[quality])
