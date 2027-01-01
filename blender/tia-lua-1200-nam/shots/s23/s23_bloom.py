"""Related tufts share a vein and spread apart at the lip of each bell."""

import numpy as np

from shots.s23.s23_silk import expose, filaments, light

DYES = {"blue": [0.34, 0.74, 1.41], "gold": [1.4, 0.79, 0.28], "rose": [1.29, 0.40, 0.54], "pearl": [0.94, 0.86, 1.06]}


def soft(u):
    u = np.clip(u, 0, 1)
    return u * u * (3 - 2 * u)


def grow(flower, seed, t, pulse=1.0, pull=0):
    age = t - flower["t"]
    rng = np.random.default_rng(812 + seed)
    n = 550 if not seed else int(rng.integers(32, 52)) * 10

    near = flower["colour"] == "pearl"
    if near:
        n = 810

    def family():
        return rng.random((n // 10, 1)).repeat(10, axis=0)

    def single():
        return rng.random((n, 1))

    phase = 6.28 * family() + 0.46 * single()
    delay = 0.31 * family() + 0.09 * single()
    spread = 1 - np.exp(-np.maximum(0, age - delay) * (0.97 + 1.35 * family()))
    opened = soft((age - delay) * 4)
    azimuth = 6.28 * family() + 0.23 * single()
    tilt = 0.21 + 1.48 * family() ** 0.68 + 0.20 * single()
    reach = (0.80 + 0.27 * family()) * (0.83 + 0.24 * single())
    failed = single() < 0.09
    reach *= np.where(failed, 0.3 + 0.42 * single(), 1)
    u = np.linspace(0, 1, 121 if near else 73 if not seed else 25)[None, :]
    blade = filaments(age, u, tilt * (0.55 + 0.45 * spread), azimuth, phase)
    if near:
        # The last crown cups the camera. The roots face us and the tips flare out past the sides.
        angle = azimuth * 0.53 - 0.17
        arc = tilt * 0.41 + 0.14 + 0.77 * u
        opening = filaments(age, u, arc, angle, phase)
        blade[..., 0] = opening[..., 0]
        blade[..., 1] = -u * (1.04 - 0.54 * u) - 0.36 * opening[..., 2] - 0.43 * u**3 * family()
        blade[..., 2] = 0.37 * u + 0.89 * opening[..., 1]
        spread = 1 - (1 - spread) ** 1.65
    elif seed:
        # Tilt the bells towards different currents, keeping a few spherical heads of down.
        roll = rng.uniform(-0.56, 0.56)
        if seed % 3 == 1:
            blade = filaments(age, u, tilt * 0.71 + 0.06, azimuth, phase)
        elif seed % 3 == 2:
            blade[..., 2] += 0.52 * u**2
        blade[..., 0], blade[..., 2] = (
            np.cos(roll) * blade[..., 0] + np.sin(roll) * blade[..., 2],
            np.cos(roll) * blade[..., 2] - np.sin(roll) * blade[..., 0],
        )
    radius = flower["r"] * spread * (0.96 + 0.04 * pulse)
    p = np.array(flower["pos"]) + (reach * radius)[..., None] * blade
    p += (radius * u**2.6)[..., None] * pull
    p[..., 2] += 0.15 * radius
    dye = np.array(DYES[flower["colour"]])
    power = pulse * opened * (0.10 + 1.56 * single() ** 2) * np.where(failed, 0.28, 1.0)
    if near:
        dye = np.array([0.32, 0.66, 1.21]) + family()[..., None] * np.array([0.95, 0.13, -0.64])
        power *= 0.41
    else:
        power *= 1.06 * np.exp(-np.linalg.norm(flower["pos"]) / 57)
    energy = light(u, phase, age, dye) * power[..., None] * (0.66 + 0.7 * u[..., None])
    tips = (3 + 11 * single()).ravel()
    return p, energy, tips * (1 if near else 0.52)


def show(hdr, z, eye, bloom):
    p, energy, tips = bloom
    expose(hdr, z, *eye.project(p, z.shape[::-1]), energy, tips)
