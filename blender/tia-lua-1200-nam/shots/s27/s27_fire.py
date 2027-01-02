"""A thin iron spray with a few much hotter, splitting grains."""
from functools import lru_cache

import numpy as np

from film import Puffs, Segments, camera_at, shot, spark_at
from kits.look import api as look
from kits.pyro import api as pyro
from kits.pyro.palette import black_body
from kits.world.paint import smoke_over

S = shot("s27")
CUE = S["pyro"][0]
SHUTTER = 1/145


def flight(p, v, age):
    drag = CUE["drag"]
    terminal = np.array([0., 0., -9.81/drag])
    return p + (v-terminal) * (-np.expm1(-age*drag)/drag) + age*terminal


@lru_cache(1)
def branches():
    """Sample the hot fraction once. Each daughter starts where the previous grain fractured."""
    rng = np.random.default_rng(CUE["seed"])
    times = rng.uniform(CUE["t"], CUE["t1"], 330)
    start = np.array([spark_at(S, max(t, S["t0"]))["pos"] for t in times])
    v = rng.normal(size=start.shape)
    v /= np.linalg.norm(v, axis=1)[:, None]
    v *= CUE["speed"]*rng.uniform(.58, 1.29, (len(v), 1))
    layers = []
    for generation, duration in enumerate([.098, .038, .021, .014]):
        n = len(v)
        life = rng.uniform(.52, 1.39, n) * duration
        power = rng.uniform(.25, 1.4, n) * CUE["power"] * .21 * .5**generation
        layers.append(np.column_stack((times, life, start, v, power)))
        if generation == 3:
            break
        # New fragments keep part of the incident velocity and kick out in all directions.
        ids = np.repeat(np.arange(n), rng.integers(3, 8, n) if generation == 0 else rng.choice([0, 0, 2, 3], n))
        times = (times+life)[ids]
        start = flight(start, v, life[:, None])[ids]
        v = v[ids]*.56 + rng.normal(size=start.shape)*(.58-.115*generation)
    return np.vstack(layers)


def forks(t):
    table = branches()
    born, life = table[:, :2].T
    active = (born < t) & (born + life + SHUTTER > t)
    q = table[active]
    age = t - q[:, 0:1]
    duration = q[:, 1:2]
    a, b = np.minimum(age, duration), np.maximum(0, age-SHUTTER)
    # Independent grains and a fading wake follow the hottest part of the track.
    rng = np.random.default_rng(CUE["seed"] + 1)
    parts = []
    for j in range(11):
        lag = 0 if not j else rng.uniform(0, 3.5, a.shape)
        u = np.maximum(0, a-lag*SHUTTER)
        tail = b if not j else np.maximum(0, u-SHUTTER*rng.uniform(.04, .25, u.shape))
        colour = black_body(CUE["kelvin"]*(1.72-.66*u[:, 0]/q[:, 1]) / (1 if not j else 1.36+.18*lag[:, 0]))
        flux = q[:, 8:9] * (a-b)/SHUTTER
        offset = 0
        if j:
            flux *= .19 * np.exp(-lag) * rng.uniform(.15, 2, a.shape)
            offset = rng.normal(size=q[:, 2:5].shape)*lag*.00041
        point = lambda s: flight(q[:, 2:5], q[:, 5:8], s)+offset
        parts.append(Segments(point(u), point(tail), colour * flux, np.full(len(q), CUE["size"]*.7)))
    return Segments.join(parts)


def shavings(base):
    """Draw a short bright tip and the cooling metal it left behind in the moving camera."""
    v = base.a - base.b
    rng = np.random.default_rng(CUE["seed"] + 2)
    parts = []
    n = (len(v), 1)
    for j in range(17):
        lag = rng.uniform(.08, 1.68, n) if j else np.zeros(n)
        width = rng.uniform(.018, .097, n) if j else rng.uniform(.15, .36, n)
        a = base.a - v*lag + rng.normal(size=v.shape) * lag * .00054
        power = rng.uniform(.032, .14, n) * np.exp(-lag*[1.35, 2.2, 3.8]) if j else np.array([.28, .46, .96])
        parts.append(Segments(a, a-v*width, base.rgb*power, base.r*.54))
    return Segments.join(parts)


def spray(hdr, z, cam, t, lens):
    if t > CUE["t1"] + CUE["life"]:
        return
    grains = pyro.segments([CUE], t, SHUTTER)
    if not len(grains.r):
        return
    # The kit's flight near plane is 35 cm. Carry the two endpoints into this macro
    # camera directly so the close half of the spray survives the dolly.
    def endpoint(points, at):
        eye = camera_at(S, at)
        return cam.pos + eye.view(points) @ np.stack((cam.right, cam.up, cam.forward))
    grains.a = endpoint(grains.a, t+.5*SHUTTER)
    grains.b = endpoint(grains.b, t-.5*SHUTTER)
    grains = Segments.join([shavings(grains), forks(t)])
    grains.one = np.full(len(grains.r), 2, np.uint8)
    look.sparks(hdr, z, cam, grains, gain=1.4, lens=(lens[0], .00046))


def smoke(hdr, z, cam, fire, t):
    # Successive tufts roll up the hot wire before the breeze takes them left.
    birth = np.arange(CUE["t"], CUE["t1"], .061)
    ids = np.flatnonzero((birth < t) & (birth > t-1.26))
    age = t - birth[ids]
    pos = fire.pos + np.stack([-.12*age + .023*np.sin(12*age-4*t), .03 + .04*age, .33*age], 1)
    puffs = Puffs(pos, .026 + .104*age, .32 * (1-age/1.26), ids)
    smoke_over(hdr, z, cam, puffs, [fire], S["look"])
