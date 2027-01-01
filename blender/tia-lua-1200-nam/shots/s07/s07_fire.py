"""Hot filings that fan out from the jet and shed smaller grains."""
import numpy as np

from film import Segments, path_at
from kits.pyro import grains
from kits.pyro.flight import fly


def filings(c, t, eye, shutter):
    spin = c.get("spin", 0)
    hz = 72 if spin else 24
    k, tail = c["drag"], .084 if spin else .19
    start = max(0, int((t - c["t"] - 1.2 * c["life"] - tail) * hz))
    stop = int((min(t, c["t1"]) - c["t"]) * hz)
    out = []
    for j in range(start, stop + 1):
        seed = c["seed"] * 10000 + j
        rng = np.random.default_rng(seed)
        born = c["t"] + (j + rng.random()) / hz
        age = t - born
        if age < 0 or born >= c["t1"]:
            continue
        n = 3 if spin else 9
        if spin:
            theta = 2 * np.pi * spin * born
            axis = np.array([np.cos(theta), np.sin(theta), .22])
            origin = path_at(c["path"], born)
        else:
            axis, origin = np.array(c["dir"]), np.array(c["pos"])
        v = axis + rng.normal(0, np.radians(c["cone"]) * .69, (n, 3))
        v *= c["speed"] * rng.uniform(.62, 1.22, (n, 1)) / np.linalg.norm(v, axis=1)[:, None]
        life = rng.uniform(.48, 1.2, n) * c["life"]
        fuel = c["power"] * rng.uniform(.16, 1.06, n)
        wind = np.zeros_like(v)
        head, vel = fly(origin, v, k, age, wind)
        hot = fuel * np.clip(1 - age / life, 0, 1) ** 1.4
        color = np.column_stack((hot, hot * .65, hot * .31))
        trail = grains.shed(origin, v, k, wind, np.full(n, 9.81 / k), 1 / k, life, fuel, (1, .33, .04), (1, .09, .005),
                            np.full(n, .62), age, tail, shutter, eye, seed, near=14, most=135, scatter=.34, grain=.00064 if spin else .0014, metal=.14, short=1.45)
        out.extend([Segments(head, head - vel * min(age, shutter), color, rng.uniform(.55, 1, n) * c["size"]), trail])
    group = Segments.join(out)
    for p in (group.a, group.b):
        p[:, 2] = np.maximum(p[:, 2], c["floor"] + .003)
    group.one = np.full(len(group.r), 2, np.uint8)
    return group
