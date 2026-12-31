"""Drag, wind and fall for bodies and the metal they shed."""
import numpy as np

from film import FILM, Segments

WIND = np.array([1.2, 0.3, 0.0])


def fly(x0, v0, k, s, wind=WIND, sink=None, settle=None):
    """Position and velocity s seconds after the start. `sink` (m/s) and `settle` (s) set the fall apart from the drag: heavy stars open fast, then rain down."""
    sink, settle = 9.81 / k if sink is None else sink, 1 / k if settle is None else settle
    e, q = np.exp(-k * s), np.exp(-s / settle)
    down = np.array([0.0, 0.0, -1.0]) * sink
    return x0 + v0 * (1 - e) / k + wind * (s - (1 - e) / k) + down * (s - settle * (1 - q)), v0 * e + wind * (1 - e) + down * (1 - q)


def smooth(a, b, x):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def wind(c):
    return np.array(c.get("wind", WIND), float)


def strand(a, b, rgb, radius, cam):
    """Meet round caps near half height. Account for the lens's minimum blur even on subpixel strands."""
    # Inset both ends by the same amount. The midpoint and integrated light are unchanged.
    delta = b - a
    middle = (a + b) * 0.5 - cam.pos
    depth = np.maximum(middle @ cam.forward, 0.001)
    projected = delta - middle * ((delta @ cam.forward) / depth)[:, None]
    length = np.sqrt((projected ** 2).sum(1))
    sigma = np.maximum(0.5 * radius, 0.75 * depth / cam.focal(FILM["size"][1]))
    inset = np.minimum(0.42, 1.13 * sigma / np.maximum(length, 1e-9))
    pad = delta * inset[:, None]
    return Segments(a + pad, b - pad, rgb, radius)
