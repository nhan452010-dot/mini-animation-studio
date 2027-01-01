"""The Girandola. Five pools of light sweep the town as the rockets rise."""
from functools import lru_cache

import numpy as np

from film import Light, Puffs, Segments, camera_at, shot
from kits import world
from kits.pyro import api as pyro
from kits.pyro import grains
from kits.pyro.palette import colour
from shots.s08.s08_rome import build

S = shot("S08")
FAN, *JETS = S["pyro"]
SAMPLES = {"look": 24, "draft": 48, "final": 128}


@lru_cache(3)
def prepare(size, quality):
    lamps = [Light(np.array(p, float), np.ones(3), r) for p, r in (
        ((-65, -64, 35), 19), ((6, -55, 51), 14), ((84, -58, 33), 19), ((6, -42, 103), 32), ((-67, -118, 26), 14))]
    return world.plates("s08", build, camera_at(S, S["t0"]), size, lamps, heart=(6, -45, 14), spp=SAMPLES[quality])


def rockets(t, eye):
    """Mortars fire in small companies. Each has its own bearing, fuse, charge and duration."""
    parts = []
    n = FAN["count"] // FAN["waves"]
    for wave, event in enumerate(S["events"]):
        age = t - event["t"]
        if not 0 < age < FAN["seconds"] + FAN["tail"]:
            continue
        seed = FAN["seed"] + 101 * wave
        rng = np.random.default_rng(seed)
        reach = FAN["height"] * np.linspace(FAN["grow"], 1, FAN["waves"])[wave]
        for bank, side in enumerate(np.linspace(-1, 1, 11)):
            rng = np.random.default_rng(seed + bank)
            u = age - .15 * abs(side) - rng.uniform(0, .07)
            if u <= 0:
                continue
            origin = np.array(FAN["pos"]) + [side * FAN["width"] * .44, -14, -7 * abs(side)]
            bearing = np.radians(FAN["fan"] * side * .83)
            a = bearing + rng.normal(0, .051, n // 11) + rng.normal(0, .14, n // 11) * (rng.random(n // 11) < .4)
            force = rng.uniform(.55, 1.05, len(a))
            velocity = np.column_stack((1.52 * np.sin(a), rng.uniform(.05, .56, len(a)), .78 * np.cos(a)))
            velocity *= (force * reach * 1.85)[:, None]
            life = FAN["seconds"] * rng.uniform(.30, .55, len(a))
            power = FAN["power"] * (.06 + rng.random(len(a)) ** 4) * force
            if u > life.max() + FAN["tail"]:
                continue
            wind = np.broadcast_to([2., .4, 0.], velocity.shape)
            sink = rng.uniform(5., 12., len(a))
            k = 1.35
            tail = grains.shed(origin, velocity, k, wind, sink, .65, life, power, colour("amber"), colour("ember"), life * 0 + .68,
                               u, FAN["tail"], 1 / 60, eye, seed + bank, near=720, scatter=2.1, short=1.35)
            parts.append(tail)

            def at(s):
                travel = (1 - np.exp(-k * s)) / k
                p = origin + velocity * travel + wind * (s - travel)
                p[:, 2] -= sink * (s - .65 * (1 - np.exp(-s / .65)))
                return p

            glow = power * np.clip((life - u) * 5, 0, 1) * min(u * 25, 1)
            parts.append(Segments(at(u), at(max(0, u - 1 / 60)), glow[:, None] * colour("gold"), np.full(len(a), FAN["size"] * .31)))
    return Segments.join(parts)


def smoke(t):
    rng = np.random.default_rng(FAN["seed"])
    age = t - np.repeat([e["t"] for e in S["events"]], 36) - rng.uniform(0, .5, 144)
    x = rng.uniform(-1, 1, len(age))
    p = np.array(FAN["pos"]) + np.column_stack((x * (35 + 28 * np.clip(age, 0, 1)) + age * 5, rng.normal(0, 12, len(x)),
                                                rng.normal(-4, 6, len(x)) + age * 9 - 10 * abs(x)))
    cover = np.clip(age * 2, 0, 1) * np.exp(-age * .65)
    return Puffs(p, 9 + age * 5, .29 * cover, np.arange(len(x)) + FAN["seed"])


def frame(t, size, quality):
    cam = camera_at(S, t)
    stars = rockets(t, cam.pos)
    jets = pyro.segments(JETS, t)
    jets.one = np.ones(len(jets.a), np.uint8)
    lights = pyro.lights(JETS, t)
    if len(stars.a):
        for part in np.array_split(np.argsort(stars.a[:, 0]), 5):
            energy = stars.rgb[part]
            if energy.sum():
                centre = np.average(stars.a[part], axis=0, weights=energy[:, 0])
                lights.append(Light(centre, energy.sum(0), 18))
    view = world.relit(prepare(size, quality), lights, cam, S["look"])
    return world.finish(S, t, cam, view, Segments.join([jets, stars]), lights, smoke(t), move=(cam, cam))
