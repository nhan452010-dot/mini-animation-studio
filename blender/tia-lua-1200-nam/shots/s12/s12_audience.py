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
        (-1.05, 1.02, 0, -4), (1.11, 1.08, .06, 11), (-1.35, 2.05, .29, -12), (1.37, 2.04, .33, 18),
        (.23, 2.48, .34, 7), (-.55, 2.08, .28, -15), (.86, 3.02, 1.23, 26), (.86, 3.02, .21, 16)
    ]):
        people.crowd(names[i], [cast[i]], [(x, y, z)], yaw, seed=i+7)
    rng = np.random.default_rng(42)
    row = [(x, rng.uniform(3, 4.4), rng.uniform(.35, .63)) for x in np.arange(-5, 5, .56)]
    people.crowd("bank", cast[:6], row, rng.uniform(-25, 25, len(row)))


@lru_cache(1)
def plates(size, quality):
    lamps = world.lamps(S["pyro"], S["t0"], S["t1"], 8)
    return world.plates("s12", build, camera_at(S, S["t0"]), size, lamps, spp={"look": 24, "draft": 48, "final": 128}[quality])
