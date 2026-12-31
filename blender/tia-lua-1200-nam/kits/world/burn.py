"""Fire that eats paper (S04, S09). Distances, including the flecks of ash, are in sheet coordinates.

    b = burn(p, spread, t)
        p (..., 2)     places on the sheet, in metres
        spread (...)   how far the fire has come past each place, in metres: speed * (t - t0) - distance to where it began. Negative: not there yet
        b.hole 0..1    the paper is gone, one looks through
        b.char 0..1    black and brittle            b.toast 0..1   brown, just before
        b.rim  0..1    the glowing edge, about 1.5 mm wide: colour it with black_body(1400 to 1900), and let it light the sheet around it
        b.lift         metres by which the edge curls up
        b.shade        multiply the paper by this raking-light factor before adding the rim
        b.flakes       0..1 coverage of drifting ash, drawn over the hole and rim
        b.flake_lift   metres above the sheet at each flake (zero elsewhere)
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
    shade: np.ndarray | None = None
    flakes: np.ndarray | None = None
    flake_lift: np.ndarray | None = None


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


@nb.njit(cache=True)
def _ash(q, s, t, seed):
    """Three staggered trains of flakes peel off, turn edge-on and drift into the opening."""
    flakes = np.zeros(len(q))
    height = np.zeros(len(q))
    for n in range(len(q)):
        if not 0.003 < s[n] < 0.044:
            continue
        # A soft gate in sheet space confines ash to the moving band just inside the rim.
        band = min(1., (s[n] - 0.003) / 0.004, (0.044 - s[n]) / 0.022)
        for layer in range(3):
            cycle = t * (2.1 + 0.46 * layer) + layer / 3
            age = cycle - np.floor(cycle)
            k = 313 * seed + int(np.floor(cycle)) * 13 + 97 * layer
            x = (q[n, 0] - 0.006 * age - 0.002 * np.sin(5 * age + layer)) / 0.010
            y = (q[n, 1] - 0.022 * age ** 1.6) / 0.010
            x, y = x + y * 0.37, y - x * 0.19
            i, j = int(np.floor(x)), int(np.floor(y))
            if _rand(i, j, k + 5) > 0.19:
                continue
            u = x - i - 0.25 - 0.50 * _rand(i, j, k)
            v = y - j - 0.25 - 0.50 * _rand(i, j, k + 1)
            spin = 5 * age + 6.28 * _rand(i, j, k + 2)
            a = u * np.cos(spin) + v * np.sin(spin)
            b = v * np.cos(spin) - u * np.sin(spin)
            length = 0.031 + 0.094 * _rand(i, j, k + 3) ** 3
            width = 0.012 + 0.029 * abs(np.sin(2.3 * spin))
            torn = b - 2.6 * a * a - 0.006 * np.sin(130 * a + spin)
            edge = (a / length) ** 2 + abs(torn / width) * (1 + 0.3 * np.sin(86 * a))
            cover = max(0., min(1., (1.25 - edge) * 2)) * band * np.sin(np.pi * age)
            if cover > flakes[n]:
                flakes[n] = cover
                height[n] = 0.006 + 0.030 * age * (0.6 + _rand(i, j, k + 4))
    return flakes, height


def burn(p, spread, t: float, seed: int = 0) -> Burn:
    shape = np.shape(spread)
    q, s = np.asarray(p, float).reshape(-1, 2), np.asarray(spread, float).reshape(-1).copy()
    for k, (size, much) in enumerate(((0.045, 0.012), (0.014, 0.0045), (0.004, 0.0014), (0.0012, 0.0005))):      # ragged from the size of a hand down to a fibre
        s += much * _noise(q, size, seed * 10 + k)
    spots = 0.5 + 0.5 * _noise(q + [0.0, 0.02 * t], 0.006, seed * 10 + 7)                                          # the edge glows in patches that wander
    step = lambda a, b, x: (lambda u: u * u * (3 - 2 * u))(np.clip((x - a) / (b - a), 0, 1))
    hole = step(0.0058, 0.0062, s)
    char = step(-0.0008, 0.0012, s)
    # Long cellulose fibres brown unevenly. Keep the flame front fixed to the sheet.
    fibres = _noise(q @ [[1., 0.], [0.25, 0.18]], 0.00013, seed * 10 + 4)
    fibres += 0.75 * _noise(q @ [[0.43, 0.16], [-1., 0.]], 0.00014, seed * 10 + 5)
    toast = step(-0.013, 0.0, s + fibres * 0.0014)
    fold = step(-0.009, 0.001, s)
    shade = 1 + 0.09 * fibres * toast - 0.36 * fold + 0.55 * step(0.001, 0.005, s)
    shade = 1 + (shade - 1) * (1 - hole)
    rim = np.exp(-((s - 0.0052) / 0.0007) ** 2) + 0.30 * np.exp(-((s - 0.0030) / 0.0020) ** 2) * spots ** 3
    rim = rim * (0.35 + 0.65 * spots) * (1 - hole)
    lift = 0.006 * step(-0.012, 0.006, s) ** 2
    flakes, height = _ash(q, s, t, seed)
    return Burn(*(x.reshape(shape) for x in (hole, char, toast, np.minimum(rim, 1), lift, shade, flakes, height)))
