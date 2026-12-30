"""What a storyboard set hands to the renderer, and small helpers that several sets use."""
from dataclasses import dataclass, field

import numpy as np

from film import Light, Puffs, Segments
from kits.pyro import rnd
from kits.pyro.palette import black_body, colour

from .shapes import Mesh, ball, join


@dataclass
class Scene:
    mesh: Mesh
    seg: Segments | None = None
    lights: list = field(default_factory=list)
    smoke: Puffs | None = None
    sky: object = None            # function (cam, size) -> hdr picture behind everything
    paint: object = None          # function (hdr, z, cam, size) that changes the picture in place


def smooth(a, b, x):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def dots(p, rgb, r) -> Segments:
    """Points of light: p (n, 3), rgb (n, 3) or (3,), r metres."""
    p = np.asarray(p, float).reshape(-1, 3)
    return Segments(p, p + 1e-6, np.broadcast_to(np.asarray(rgb, float), (len(p), 3)).copy(), np.broadcast_to(np.asarray(r, float), (len(p),)).copy())


def lines(p, rgb, r) -> Segments:
    """Glowing threads: p (n, m, 3) points along n threads; rgb per thread or per piece, as intensity per piece."""
    p = np.asarray(p, float)
    a, b = p[:, :-1].reshape(-1, 3), p[:, 1:].reshape(-1, 3)
    e = np.asarray(rgb, float)
    e = np.broadcast_to(e[:, None] if e.ndim == 2 else e, (p.shape[0], p.shape[1] - 1, 3)).reshape(-1, 3)
    return Segments(a, b, e.copy(), np.full(len(a), float(r)))


def mist(n, x, y, z, r, density, seed=1, drift=(0.0, 0.0, 0.0), t=0.0) -> Puffs:
    """A bank of haze or low cloud."""
    i = np.arange(n)
    p = np.stack([lo + (hi - lo) * rnd.uniform(seed, i, k) for k, (lo, hi) in enumerate((x, y, z))], -1) + np.asarray(drift, float) * t
    return Puffs(p, r * (0.6 + 0.8 * rnd.uniform(seed, i, 4)), np.full(n, density), seed * 50.0 + i)


def rays(cam, size):
    """View direction of every pixel, (h, w, 3), unit length."""
    w, h = size
    f = cam.focal(h)
    vx, vy = np.meshgrid((np.arange(w) + 0.5 - w / 2) / f, (h / 2 - np.arange(h) - 0.5) / f)
    d = cam.forward + vx[..., None] * cam.right + vy[..., None] * cam.up
    return d / np.linalg.norm(d, axis=-1, keepdims=True)


def noise(p, seed=0, octaves=5):
    """Soft 3D noise about 0..1, from sums of turned sines: rough, but the same everywhere."""
    p = np.asarray(p, float)
    out, amp, total = np.zeros(p.shape[:-1]), 1.0, 0.0
    for o in range(octaves):
        d = rnd.directions(seed + 17 * o, np.arange(4)) * 1.93 ** o
        s = sum(np.sin(p @ d[k] * 2.1 + 6.28 * rnd.uniform(seed + o, np.array([k]), 7)[0] + 1.5 * np.sin(p @ d[(k + 1) % 4] * 1.3)) for k in range(4)) / 4
        out += amp * s
        total += amp
        amp *= 0.56
    return np.clip(0.5 + 0.75 * out / total, 0, 1)


__all__ = ["Light", "Mesh", "Puffs", "Scene", "Segments", "ball", "black_body", "colour", "dots", "join", "lines", "mist", "noise", "rays", "rnd", "smooth"]
