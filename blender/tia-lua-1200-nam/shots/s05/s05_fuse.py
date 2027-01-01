"""A fuse progresses through unevenly spaced knots. Position drives both the
two-frame pressure flash and the launch of folded paper from the wrapper."""

from functools import lru_cache

import numpy as np

from film import Light, Puffs, Segments
from kits.pyro import api as pyro, grains, rnd
from shots.s03.s03_flight import triangles


def knots(c):
    n = c["count"]
    i = np.arange(n)
    # Same ignition times and centres as the kit's crackers.
    times = c["t"] + (c["t1"] - c["t"]) * (i + 0.8 * rnd.uniform(c["seed"], i, 1)) / n
    centres = c["pos"] + np.subtract(c["along"], c["pos"]) * ((i + 0.5) / n)[:, None]
    return times, centres


def light(c, t, head):
    times, centres = knots(c)
    age = t - times
    i = np.flatnonzero((age >= 0) & (age < 2 / 30))
    if not len(i):
        return [Light(head["pos"], np.array([1.17, 0.42, 0.058]), 0.12)]
    pulse = (0.95 + 0.7 * np.sin(33 * times[i]) + 0.28 * np.sin(77 * times[i])) * (1 + 1.9 * rnd.uniform(c["seed"], i, 10) ** 2)
    energy = (0.36 + 1.12 * (age[i] < 1 / 30)) * pulse
    # Combine coincident charges at their centre of energy.
    return [Light(np.average(centres[i], axis=0, weights=energy), np.array([1.0, 0.53, 0.205]) * energy.sum() * 0.87, 0.23)]


def shower(c, t, cam, head):
    times, centres = knots(c)
    metal = pyro.segments([c], t, 1 / 165)
    white = np.linalg.norm(metal.a - metal.b, axis=1) < 1.0e-6
    metal.one = np.ones(len(metal.r), np.uint8)
    metal.rgb *= np.where(white, 0.112, 0.021)[:, None]
    metal.r[white] *= 0.235
    parts = [metal]
    for i in np.flatnonzero((times < t) & (times > t - 0.31)):
        n = c["sparks"]
        j = i * n + np.arange(n)
        v = rnd.directions(c["seed"], j, 2) * (c["speed"] * (0.3 + 0.7 * rnd.uniform(c["seed"], j, 5)))[:, None]
        life = 0.34 * (0.4 + 0.6 * rnd.uniform(c["seed"], j, 6))
        parts.append(
            grains.shed(
                centres[i],
                v,
                4.0,
                np.tile([1.2, 0.3, 0.0], (n, 1)),
                np.full(n, 9.81 / 4),
                0.25,
                life,
                np.full(n, 0.00047),
                [1, 0.49, 0.061],
                [1, 0.19, 0.004],
                np.full(n, 0.42),
                t - times[i],
                0.114,
                1 / 300,
                cam.pos,
                int(i) + 37,
                most=151,
                scatter=0.24,
                grain=0.00057,
                metal=0.11,
            )
        )
    # Fast fragments strike the stones and come back up, losing energy.
    i = np.flatnonzero((times < t) & (times > t - 0.48))
    j = np.repeat(i, 9)
    k = j * 9 + np.tile(np.arange(9), len(i))
    age = t - times[j]
    v = rnd.directions(c["seed"], k, 16) * 6 - [0, 1.2, 6.7]
    hit = (v[:, 2] + np.sqrt(v[:, 2] ** 2 + 19.62 * centres[j, 2])) / 9.81

    def skip(a):
        u = np.maximum(a - hit, 0)
        p = centres[j] + v * (a - 0.4 * u)[:, None]
        p[:, 2] = np.where(u > 0, 1.45 * u - 4.905 * u * u, p[:, 2] - 4.905 * a * a)
        return p

    p, q = skip(age), skip(np.maximum(age - 0.005, 0))
    e = rnd.uniform(c["seed"], k, 19) * 0.0007 * np.maximum(0, 1 - age / 0.48) ** 1.7
    parts.append(Segments(p, q, e[:, None] * [1, 0.34, 0.048], np.full(len(j), 0.00073), np.ones(len(j), np.uint8)))
    if t >= c["t1"]:
        parts.append(spin(t - c["t1"], head["pos"]))
    fire = Segments.join(parts)
    fire.rgb[:, 2] *= 0.23
    fire.rgb[:, 1] *= 0.87
    return fire


def spin(age, origin):
    rng = np.random.default_rng(139)
    u = rng.uniform(0, min(0.088, age), 155)
    theta = (age - u) * 96
    r = 0.009 + u * rng.uniform(1.05, 2.4, len(u))
    p = origin + np.stack((r * np.cos(theta), r * np.sin(theta), u * rng.uniform(-0.35, 0.76, len(u))), axis=1)
    return Segments(p, p - [0, 0.003, 0], (0.00024 * (1 - u / 0.09) ** 2)[:, None] * [1, 0.52, 0.09], np.full(len(u), 0.00088), np.ones(len(u), np.uint8))


def smoke(c, t):
    times, centres = knots(c)
    i = np.flatnonzero((t > times) & (t - times < 1.6))
    a = t - times[i]
    pos = centres[i] + rnd.directions(c["seed"], i, 27) * np.sqrt(a[:, None]) * 0.54 + a[:, None] * [0.31, 0.11, 0.58]
    return Puffs(pos, 0.045 + 0.69 * np.sqrt(a), 0.55 * (1 - a / 1.6), i + 81.0)


@lru_cache(maxsize=1)
def scraps(seed, n):
    rng = np.random.default_rng(seed)
    m = 3000
    index = np.arange(m) % n
    angle = rng.uniform(0, 2 * np.pi, m)
    v = np.stack([np.sin(angle), rng.uniform(-0.93, 0.48, m), np.cos(angle)], 1) * rng.uniform(3, 11, (m, 1))
    return index, v, rng.uniform(0.01, 0.03, m), rng.uniform(0.28, 0.64, m), rng.uniform(-54, 54, (m, 3)), rng.uniform(0.3, 1, m)


def wrappers(c, t, cam, size, view, lights):
    from scipy.spatial.transform import Rotation

    times, centres = knots(c)
    index, v, long, aspect, rate, dye = scraps(c["seed"], len(times))
    a = t - times[index]
    active = (a >= 0) & (a < 1.3)
    age = a[active, None]
    k = 3.1
    drift = np.array([0.48, 0.13, -3.5])
    p = centres[index[active]] + age * drift + (v[active] - drift) * (1 - np.exp(-age * k)) / k
    p[:, 2] = np.maximum(0.009, p[:, 2])
    rotations = Rotation.from_rotvec(rate[active] * (age + 0.14)).as_matrix()
    u = rotations[:, :, 0] * long[active, None] * 0.5
    w = rotations[:, :, 1] * (long * aspect)[active, None] * 0.5
    crease = rotations[:, :, 2] * long[active, None] * 0.155
    corners = p[:, None] + np.stack([-u - w, -u + w, w + crease, -w + crease, u + w, u - w], 1)
    face = np.array([[0, 1, 2], [0, 2, 3], [3, 2, 4], [3, 4, 5]])
    f = face[None] + 6 * np.arange(len(p))[:, None, None]
    li = lights[0]
    power = li.rgb[0] / (0.11 + np.sum((li.pos - p) ** 2, axis=1))
    glint = np.abs(rotations[:, :, 2] @ cam.forward)
    shade = dye[active] * (0.43 + 0.84 * glint) * (0.33 + 1.05 * power)
    ink = shade[:, None] * [1, 0.018, 0.005]
    colour = (ink[:, None] * np.array([1.0, 1.0, 0.47, 0.47])[None, :, None]).reshape(-1, 3)
    triangles(*cam.project(corners.reshape(-1, 3), size), f.reshape(-1, 3), colour, view.hdr, view.z)
    # Braided cord, red cylinders with dark clay ends and two gilt bands.
    future = np.flatnonzero(times > t)
    if not len(future):
        return
    i = future[:23]
    attach = centres[i] + [0, 0, 0.046]
    side = np.where(i % 2, 1, -1)
    end = attach + np.stack((side * 0.083, 0.024 * np.sin(i), -0.113 + 0.017 * np.sin(7 * i)), 1)
    distance = np.linalg.norm(attach - li.pos, axis=1)
    light = 0.37 + 1.04 * li.rgb[0] / (0.14 + distance**2)
    cord = np.vstack([li.pos, attach])
    tube(view, cam, size, cord[:-1], cord[1:], 0.0033, np.tile([0.16, 0.048, 0.009], (len(i), 1)))
    for lo, hi, rgb in [
        (0, 0.08, [0.09, 0.025, 0.006]),
        (0.08, 0.14, [0.89, 0.42, 0.071]),
        (0.14, 0.88, [0.74, 0.012, 0.004]),
        (0.88, 0.94, [0.93, 0.4, 0.08]),
        (0.94, 1.0, [0.44, 0.008, 0.002]),
    ]:
        tube(view, cam, size, attach + lo * (end - attach), attach + hi * (end - attach), 0.016, light[:, None] * rgb)


def tube(view, cam, size, a, b, r, colour):
    d = b - a
    d /= np.maximum(1.0e-8, np.linalg.norm(d, axis=1, keepdims=True))
    x = np.cross(d, [1.0, 0.0, 0.0])
    x /= np.maximum(1.0e-8, np.linalg.norm(x, axis=1, keepdims=True))
    y = np.cross(d, x)
    theta = np.arange(12) * np.pi / 6
    n = x[:, None] * np.cos(theta)[None, :, None] + y[:, None] * np.sin(theta)[None, :, None]
    vertices = np.concatenate([a[:, None] + r * n, b[:, None] + r * n, b[:, None]], axis=1)
    j = np.arange(12)
    l = (j + 1) % 12
    f = np.stack([np.stack([j, j + 12, l], 1), np.stack([l, j + 12, l + 12], 1), np.stack([l + 12, j + 12, j * 0 + 24], 1)], 1).reshape(-1, 3)
    faces = f[None] + 25 * np.arange(len(a))[:, None, None]
    shade = 0.11 + 0.74 * np.maximum(0, n @ np.array([0.32, 0.72, 0.62]))
    rgb = np.repeat(shade[:, :, None] * colour[:, None], 3, 1)
    rgb[:, 2::3] = colour[:, None] * 0.045
    triangles(*cam.project(vertices.reshape(-1, 3), size), faces.reshape(-1, 3), rgb.reshape(-1, 3), view.hdr, view.z)
