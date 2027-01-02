"""The fire that falls through the workshop."""

import cv2
import numpy as np

from s01_workshop import trace, workshop_ember
from kits.world.paint import smoke_over
from film import Light, Puffs, Segments, Frame, sample, camera_at, lens_at, shot
from kits import ember
from kits.pyro import api as pyro
from kits.look import api as look

S = shot("S01")


def prepare(size, quality):
    pass


def air(hdr, z, cam, t, k, room):
    # The rising column displaces only the distant outlines behind the brazier.
    h, w = z.shape
    cue = S["pyro"][0]
    x, y, d = cam.project(cue["pos"], (w, h))
    if d > 0.02 and x > -w * 0.5 and t < cue["t1"]:
        unit = cam.focal(h) * cue["width"] / d
        v, u = np.indices(z.shape, dtype=np.float32)
        a, b = (u - x) / unit, (y - v) / unit
        wave = np.sin(28 * b - 27 * t + 3 * np.sin(7 * a + t)) + np.sin(44 * b + 8 * a - 35 * t)
        warp = unit * 0.011 * wave * np.exp(-3 * a * a - b * b * 0.3) * np.clip(b, 0, 1)
        hdr[:] = cv2.remap(hdr, (u + warp).astype(np.float32), v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    lens = lens_at(S, t)
    look.sparks(hdr, z, cam, pyro.segments(S["pyro"], t), gain=0.14, lens=lens)
    rng = np.random.default_rng(11)
    p = rng.uniform([-0.53, -0.1, 0], [0.4, 0.2, 0.41], (6000, 3))
    p[:, 2] += 0.009 * np.sin(3 * p[:, 0] + t)
    d = np.linalg.norm(p - k["pos"], axis=1)
    p = p[d < 0.1]
    lit = (1 - d[d < 0.1] / 0.1) ** 3
    dust = Segments(p, p + [0.0001, 0, 0.00015], lit[:, None] * [5e-8, 2e-8, 5e-9] * room, np.full(len(p), 0.0001))
    look.sparks(hdr, z, cam, dust, lens=lens)
    # Steam from the vessel, light from the coals. A thread of smoke trails the spark.
    u = (np.arange(32) / 32 - t * 0.68) % 1
    steam = np.stack((0.018 * np.sin(9 * u - 3 * t), 0.012 * np.sin(10 * u), 0.22 * u), 1) + [-0.53, 0.233, 0.255]
    thin = np.stack((np.sin(8 * u - 6 * t) * u, 0.4 + u * 0.5, 1 + u * 3), 1) * k["r"] + k["pos"]
    puffs = Puffs(
        np.vstack((steam, thin)), np.r_[0.013 + 0.046 * u, k["r"] * (0.35 + u * 0.5)], np.r_[0.18 * (1 - u), 0.062 * room * (1 - u)], np.arange(64)
    )
    lights = [
        Light(np.array(cue["pos"]), cue["power"] * np.array([1, 0.46, 0.18]), 0.04),
        Light(k["pos"], k["r"] ** 2 * np.array([160, 46, 12]), k["r"]),
    ]
    smoke_over(hdr, z, cam, puffs, lights, S["look"])


def frame(t, size, quality):
    cam, k = camera_at(S, t), workshop_ember(t)
    w, h = size
    hdr = np.zeros((h, w, 3), np.float32)
    z = np.full((h, w), np.inf, np.float32)
    room = sample([p["t"] for p in S["room"]], [p["light"] for p in S["room"]], t)
    if room > 0:
        hdr, z = trace(t, cam, size, quality)
        hdr *= room
        air(hdr, z, cam, t, k, room)
        # A graduated exposure keeps the lower title clear during the orbit.
        if t < 3.85:
            fall = np.clip((np.arange(h) / h - 0.33) / 0.41, 0, 1)
            stops = sample([0.9, 1.24, 2.85, 3.4, 3.85], [0, 6, 6, 4, 0], t)
            hdr *= np.exp2(-stops * fall**2 * (3 - 2 * fall))[:, None, None]
    ember.draw(
        hdr,
        z,
        cam,
        k["pos"],
        k["r"],
        t,
        k["kelvin"],
        k["tint"],
        k["power"] * sample([0.85, 1.4, 2.15, 2.85], [1, 0.22, 0.28, 1], t) * (1 + 10 * np.clip(1 - k["r"] * cam.focal(h) / cam.view(k["pos"])[2] / h / 0.036, 0, 1) ** 2),
    )
    if t >= 2:
        return Frame(hdr, z)
    focus, aperture = lens_at(S, t)
    return Frame(look.defocus(hdr, z, cam, (focus, aperture * sample([0, 0.65, 1.35, 2], [1, 0.22, 0.035, 0], t))), z)
