"""S03. Two exposures of a workshop caught between the pressure waves."""

from functools import lru_cache

import numpy as np

from film import Camera, Light, Segments, camera_at, shot, spark_at
from kits import world
from kits.pyro import api as pyro
from shots.s03 import s03_workshop as workshop
from shots.s03 import s03_flight as flight, s03_fire as fire

S = shot("S03")
BANG, ROOF, *REST = S["pyro"]
LAMPS = [
    Light(np.array(p), np.ones(3), r)
    for p, r in [((0, -2.65, 1.5), 0.85), ((-2, -2.39, 1.6), 0.65), ((2, -2.39, 1.6), 0.65), ((-0.6, 0, 5), 2), ((0, 0, 1.8), 1)]
]


@lru_cache(maxsize=2)
def plate(size, quality, opened):
    cam = camera_at(S, S["t0"], jolt=-1)
    return world.plates(
        "kiln" + str(opened),
        workshop.broken if opened else workshop.whole,
        cam,
        size,
        LAMPS,
        key=S["look"]["key"]["dir"],
        spp={"look": 12, "draft": 24, "final": 48}[quality],
    )


def prepare(size, quality):
    flight.cast()
    for name in ("window-fire", "roof-fire", "smoke-column"):
        fire.element(name)
    for opened in (False, True):
        plate(size, quality, opened)


def frame(t, size, quality):
    cam = camera_at(S, t)
    p = plate(size, quality, t >= ROOF["t"])
    # Leave room at the plate boundary for the initial pressure wave.
    guard = 1 - 0.065 * np.exp(-5 * (t - S["t0"]))
    angle = 2 * np.degrees(np.arctan(np.tan(np.radians(cam.vfov / 2)) * guard * cam.pos[1] / p.cam.pos[1]))
    cam = Camera(p.cam.pos, cam.right, cam.up, cam.forward, angle)
    lights = illumination(t)
    view = world.relit(p, lights, cam, S["look"])
    fire.mountains(cam, view, S, t)
    fire.blaze(cam, view, S, t)
    layers(view, cam, t, size)
    # A zoom approximates the dolly at the house, but misses the nearby coal
    # by 53 pixels at the cut. Translate its track so its centre projects
    # exactly where the moving camera sees it, keeping its apparent radius.
    scene = S
    offset = np.zeros(3)
    if (point := spark_at(S, t)) is not None:
        moving = camera_at(S, t)
        depth = moving.view(point["pos"])[2]
        offset = cam.pos - moving.pos + cam.forward * depth * (cam.focal(1) / moving.focal(1) - 1)
        scene = dict(S, spark=[dict(k, pos=k["pos"] + offset) for k in S["spark"]])
    sparks = Segments.join([embers(t, cam, offset), flight.trails(t, S, cam)])
    return world.finish(scene, t, cam, view, sparks, lights, flight.sleeve(t, S), own_spark=True, move=(cam, cam))


def illumination(t):
    # The quick white pressure front reaches the trees well before the red afterglow.
    a, b = t - BANG["t"], t - ROOF["t"]
    flash = lambda s: np.exp(-11 * s) if s >= 0 else 0
    glow = 1 + 0.18 * np.sin(17 * a) + 0.09 * np.sin(32 * a)
    fire = np.array([1.0, 0.285, 0.043])
    hot = np.array([1.0, 0.79, 0.54])
    powers = [24, 11, 11, 238 if b >= 0 else 4, 208]
    bursts = [210 * flash(a), 95 * flash(a), 95 * flash(a), 880 * flash(b), 2100 * flash(a) + 350 * flash(b)]
    return [Light(li.pos, k * glow * fire + v * hot, li.size) for li, k, v in zip(LAMPS, powers, bursts)]


def embers(t, cam, offset):
    from kits.pyro import grains

    parts = []
    # Updraught at the two broken eaves carries light past the black pines.
    for side in (-1, 1):
        drift = dict(
            REST[-1],
            pos=[side * 1.85, -1.98, 3.15],
            t=ROOF["t"],
            dir=[side * 0.63, -0.26, 1],
            seed=211 + side,
            rate=940,
            uneven=1,
            cone=46,
            power=0.18,
            speed=9.4,
        )
        dust = pyro.segments([drift], t, 1 / 90)
        dust.rgb *= 0.013
        dust.r *= 0.45
        dust.one = np.ones(len(dust.r), np.uint8)
        parts.append(dust)
    if (point := spark_at(S, t)) is not None:
        # Small white core and a wake that follows the actual brush hand-off.
        age = t - S["spark"][0]["t"]
        rng = np.random.default_rng(305)
        lag = np.minimum(age, 0.24 * rng.random(170) ** 2)
        path = np.array([spark_at(S, t - u)["pos"] for u in lag])
        path += rng.normal(0, 0.45, path.shape) * lag[:, None]
        e = 0.0025 * rng.random(len(path)) ** 2 * (1 - lag / 0.24) ** 2
        path[0] = point["pos"]
        path += offset
        # The coal itself: a clump of needles round a small white kernel, never a disc.
        away = rng.normal(size=(len(path), 3))
        away /= np.linalg.norm(away, axis=1, keepdims=True)
        reach = 0.03 + 0.16 * rng.random(len(path)) ** 3
        parts.append(Segments(path, path + away * reach[:, None], 0.55 * e[:, None] * [1, 0.50, 0.14], np.full(len(path), 0.0011), np.full(len(path), 2, np.uint8)))
        n = 120
        out = rng.normal(size=(n, 3))
        out /= np.linalg.norm(out, axis=1, keepdims=True)
        far = 0.012 + 0.27 * rng.random(n) ** 2.2
        core = path[0]
        start = core + out * far[:, None] - [0, 0, 0.5] * far[:, None] ** 2
        end = start + (out - [0, 0, 1] * far[:, None]) * (0.018 + 0.05 * rng.random((n, 1)) ** 2)
        e = 0.00040 * rng.random(n) ** 2 * (1 - far / 0.30)
        parts.append(Segments(start, end, e[:, None] * [1, 0.56, 0.17], np.full(n, 0.0010), np.full(n, 2, np.uint8)))
        parts.append(Segments(core[None], core[None] + [0, 0, 0.001], np.array([[0.030, 0.022, 0.012]]), np.array([0.010]), np.ones(1, np.uint8)))
    for cue in (BANG, ROOF, REST[-1]):
        age = t - cue["t"]
        if age <= 0:
            continue
        head = pyro.segments([cue], t, 1 / 205)
        head.rgb *= [0.028, 0.029, 0.027]
        head.r *= 0.58
        head.one = np.ones(len(head.r), np.uint8)
        parts.append(head)
        if cue is REST[-1] or age >= cue["life"]:
            continue
        # Recover the actual launch velocities, excluding the broad flash.
        start = pyro.segments([cue], cue["t"] + 0.001, 0.001)
        v = (start.a - start.b)[: cue["count"] : 4] * 1000
        n = len(v)
        tail = grains.shed(
            cue["pos"],
            v,
            1.4,
            np.tile([1.2, 0.3, 0], (n, 1)),
            np.full(n, 7.0),
            0.72,
            np.full(n, cue["life"] * 0.66),
            np.full(n, 0.007),
            [1, 0.72, 0.22],
            [1, 0.24, 0.003],
            np.full(n, 0.4),
            age,
            0.26,
            1 / 185,
            cam.pos,
            cue["seed"],
            most=190,
            scatter=0.47,
            grain=0.0016,
        )
        tail.rgb *= [1, 0.92, 0.16]
        parts.append(tail)
    fire = Segments.join(parts)
    for p in (fire.a, fire.b):
        p[:, 2] = np.maximum(p[:, 2], -0.23 * p[:, 2])
    return fire


def layers(view, cam, t, size):
    total = np.zeros_like(view.hdr)
    free = np.zeros_like(view.sky)
    count = 7 if size[0] > 1000 else 3
    for j, dt in enumerate(np.linspace(-1 / 120, 1 / 120, count)):
        image, z = view.hdr.copy(), view.z.copy()
        flight.debris(t + dt, S, cam, size, image, z)
        flight.people_at(t + dt, S, cam, size, image, z)
        total += image
        free += z >= view.z
        if j == count // 2:
            depth = z
    view.hdr, view.z, view.sky = total / count, depth, view.sky * free / count
