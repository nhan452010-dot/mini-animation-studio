"""A blast of hot salt. Resolve each star into a hot point and cooling grains."""
import numpy as np

from film import Segments
from kits.pyro import api as pyro
from kits.pyro import grains
from kits.pyro.palette import colour


def spray(cue, t, cam):
    age = t-cue["t"]
    if age < 0 or age >= cue["life"]:
        return None
    # The flash itself is in the gas and in the lamp. Recover launch velocities
    # from the kit before drag or gravity has had time to bend the paths.
    c = {**cue, "flash": 0}
    dt = 1e-5
    start = pyro.segments([c], c["t"]+dt, dt)
    velocity = (start.a - start.b) / dt
    k, count = c["drag"], c["count"]
    hue = colour(c["colour"])
    wind = np.broadcast_to(np.array(c["wind"], float), velocity.shape)
    power = start.rgb.max(1)
    tail = grains.shed(c["pos"], velocity, k, wind, np.full(count, 9.81/k), 1/k,
                       np.full(count, c["life"]*.58), power*.045, hue, hue, np.ones(count), age, .078, .0025,
                       cam.pos, c["seed"], near=12, most=165, scatter=.048, grain=.00011, metal=.14, short=1.8)
    heads = pyro.segments([c], t, .002)
    # A very short white core inside the longer exposure of the coloured vapour.
    scale = heads.rgb.max(1, keepdims=True)
    white = Segments(heads.a, heads.a, scale * np.array([1., .93, .8]) * .034, heads.r*.36)
    halo = Segments(heads.a, heads.a, heads.rgb*.082, heads.r*1.7)
    fire = Segments.join([tail, halo, white])
    keep = fire.a[:, 2] > 0
    return Segments(fire.a[keep], fire.b[keep], fire.rgb[keep], fire.r[keep], fire.one[keep])
