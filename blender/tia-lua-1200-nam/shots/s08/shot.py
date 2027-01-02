"""The Girandola. Five pools of light sweep the town as the rockets rise."""
from functools import lru_cache

import numpy as np

from film import Light, Puffs, Segments, camera_at, shot, spark_at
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
            velocity = np.column_stack((1.52 * np.sin(a), rng.uniform(.10, .49, len(a)), (.56 + .50 * wave / 3) * np.cos(a)))
            velocity *= (force * reach * 1.85)[:, None]
            life = FAN["seconds"] * rng.uniform(.30, .55, len(a))
            power = FAN["power"] * (.06 + rng.random(len(a)) ** 4) * force
            if u > life.max() + FAN["tail"]:
                continue
            wind = np.broadcast_to([2., .4, 0.], velocity.shape)
            sink = rng.uniform(5., 12., len(a))
            k = 1.35
            tail = grains.shed(origin, velocity, k, wind, sink, .65, life, power, colour("amber"), colour("ember"), life * 0 + .68,
                               u, FAN["tail"], 1 / 60, eye, seed + bank, near=1150, scatter=2.6, short=1.12, pale=.15, metal=.03)
            parts.append(tail)

            def at(s):
                travel = (1 - np.exp(-k * s)) / k
                p = origin + velocity * travel + wind * (s - travel)
                p[:, 2] -= sink * (s - .65 * (1 - np.exp(-s / .65)))
                return p

            glow = .52 * power * np.clip((life - u) * 5, 0, 1) * min(u * 25, 1)
            parts.append(Segments(at(u), at(max(0, u - 1 / 60)), glow[:, None] * colour("gold"), np.full(len(a), FAN["size"] * .16), np.ones(len(a), np.uint8)))
    return Segments.join(parts)


def smoke(t):
    rng = np.random.default_rng(FAN["seed"])
    age = t - np.repeat([e["t"] for e in S["events"]], 36) - rng.uniform(0, .5, 36 * len(S["events"]))
    x = rng.uniform(-1, 1, len(age))
    p = np.array(FAN["pos"]) + np.column_stack((x * (35 + 28 * np.clip(age, 0, 1)) + age * 5, rng.normal(0, 12, len(x)),
                                                rng.normal(-4, 6, len(x)) + age * 9 - 10 * abs(x)))
    cover = np.clip(age * 2, 0, 1) * np.exp(-age * .65)
    return Puffs(p, 9 + age * 5, .29 * cover, np.arange(len(x)) + FAN["seed"])


def leader(t, cam):
    """Pin the pilot to the cut. Clear the parapet along the viewing ray at ignition,
    and keep the last coal in the lens kit's working range as it reaches the bank."""
    particle = spark_at(S, t)
    depth = cam.view(particle["pos"])[2]
    centre = cam.pos + (particle["pos"] - cam.pos) * np.clip(depth, 81, 146) / depth
    r = particle["r"] * np.linalg.norm(centre - cam.pos) / np.linalg.norm(particle["pos"] - cam.pos)
    rng = np.random.default_rng(FAN["seed"])
    i = np.arange(140)
    age = (t - S["t0"] + i * .00093) % .13
    strength = rng.uniform(.1, 1, len(i)) * (1 - age / .13)**2
    drift = rng.normal(0, 1, (len(i), 3)) * age[:, None] * r * 10
    start = np.array([spark_at(S, max(t - a, S["t0"]))["pos"] for a in age])
    cloud = cam.pos + (start - cam.pos) * np.clip(cam.view(start)[:, 2:], 81, 146) / cam.view(start)[:, 2:] + drift
    point = Segments(centre[None], centre[None], colour("gold")[None] * 710 * r**2, np.array([r]))
    trail = Segments(cloud, cloud - .08 * drift, strength[:, None] * colour("amber") * 5 * r**2, np.full(len(i), .09 * r))
    return Segments.join([point, trail])


def frame(t, size, quality):
    cam = camera_at(S, t)
    stars = rockets(t, cam.pos)
    batteries = [dict(c, uneven=1) for c in JETS]
    jets = pyro.segments(batteries, t)
    lights = pyro.lights(batteries, t)
    if len(stars.a):
        for part in np.array_split(np.argsort(stars.a[:, 0]), 5):
            energy = stars.rgb[part]
            if energy.sum():
                centre = np.average(stars.a[part], axis=0, weights=energy[:, 0])
                lights.append(Light(centre, energy.sum(0), 18))
    view = world.relit(prepare(size, quality), lights, cam, S["look"])
    fire = Segments.join([jets, stars, leader(t, cam)])
    frame = world.finish(S, t, cam, view, fire, lights, smoke(t), own_spark=True, move=(cam, cam))
    # Pull up the steep facets in the foreground, where Fresnel losses are strongest.
    slope = np.clip((np.arange(size[1], dtype=np.float32) / size[1] - .59) / .41, 0, 1)
    frame.hdr *= (1 + 1.12 * np.minimum(1., slope[:, None] * 1.8) * view.wet)[..., None]
    return frame
