"""Fire that eats paper (S04, S09). Version 0 works; card B1 makes the inside better, name and meaning stay.

    b = burn(p, spread, t)
        p (..., 2)     places on the sheet, in metres
        spread (...)   how far the fire has come past each place, in metres: speed * (t - t0) - distance to where it began. Negative: not there yet
        b.hole 0..1    the paper is gone, one looks through
        b.char 0..1    black and brittle            b.toast 0..1   brown, just before
        b.rim  0..1    the glowing edge, about 1.5 mm wide: colour it with black_body(1400 to 1900), and let it light the sheet around it
        b.lift         metres by which the edge curls up
"""
from dataclasses import dataclass

import numba as nb
import numpy as np


@dataclass
class Burn:
    hole: np.ndarray
    char: np.ndarray
    toast: np.ndarray
    rim: np.ndarray
    lift: np.ndarray


@nb.njit(cache=True)
def _rand(x, y, k):
    n = (x * 73856093) ^ (y * 19349663) ^ (k * 83492791)
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 15)) * 2246822519) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF) / 16777216.0


@nb.njit(cache=True)
def _noise(p, size, k):
    """Soft noise of -1 to 1 with spots of the given size (m)."""
    out = np.empty(len(p))
    for n in range(len(p)):
        x, y = p[n, 0] / size, p[n, 1] / size
        i, j = int(np.floor(x)), int(np.floor(y))
        u, v = x - i, y - j
        u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        a, b, c, d = _rand(i, j, k), _rand(i + 1, j, k), _rand(i, j + 1, k), _rand(i + 1, j + 1, k)
        out[n] = 2 * ((a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v) - 1
    return out


def burn(p, spread, t: float, seed: int = 0) -> Burn:
    shape = np.shape(spread)
    q, s = np.asarray(p, float).reshape(-1, 2), np.asarray(spread, float).reshape(-1).copy()
    for k, (size, much) in enumerate(((0.045, 0.012), (0.014, 0.0045), (0.004, 0.0014), (0.0012, 0.0005))):      # ragged from the size of a hand down to a fibre
        s += much * _noise(q, size, seed * 10 + k)
    spots = 0.5 + 0.5 * _noise(q + [0.0, 0.02 * t], 0.006, seed * 10 + 7)                                          # the edge glows in patches that wander
    step = lambda a, b, x: (lambda u: u * u * (3 - 2 * u))(np.clip((x - a) / (b - a), 0, 1))
    hole = step(0.0058, 0.0062, s)
    char = step(-0.0008, 0.0012, s)
    toast = step(-0.011, 0.0, s)
    rim = np.exp(-((s - 0.0052) / 0.0007) ** 2) + 0.30 * np.exp(-((s - 0.0030) / 0.0020) ** 2) * spots ** 3
    rim = rim * (0.35 + 0.65 * spots) * (1 - hole)
    lift = 0.006 * step(-0.012, 0.006, s) ** 2
    return Burn(*(x.reshape(shape) for x in (hole, char, toast, np.minimum(rim, 1), lift)))
