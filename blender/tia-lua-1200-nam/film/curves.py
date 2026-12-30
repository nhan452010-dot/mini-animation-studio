"""Smooth curves through keys: monotone cubic (PCHIP), so nothing overshoots a key. Works on scalars and vectors."""
import numpy as np


def _slopes(x, y):
    h, d = np.diff(x), np.diff(y, axis=0) / np.diff(x)[:, None]
    m = np.zeros_like(y)
    m[0], m[-1] = d[0], d[-1]
    if len(x) > 2:
        w1, w2 = (2 * h[1:] + h[:-1])[:, None], (h[1:] + 2 * h[:-1])[:, None]
        same = d[:-1] * d[1:] > 0
        with np.errstate(divide="ignore", invalid="ignore"):
            m[1:-1] = np.where(same, (w1 + w2) / (w1 / d[:-1] + w2 / d[1:]), 0)
    return m


def sample(times, values, t):
    """Value at t; before the first and after the last key the end values are kept."""
    x, y = np.asarray(times, float), np.asarray(values, float)
    flat = y.ndim == 1
    y = y[:, None] if flat else y
    if len(x) == 1 or t <= x[0]:
        out = y[0]
    elif t >= x[-1]:
        out = y[-1]
    else:
        i = int(np.searchsorted(x, t, side="right") - 1)
        h, m = x[i + 1] - x[i], _slopes(x, y)
        u = (t - x[i]) / h
        out = ((1 + 2 * u) * (1 - u) ** 2 * y[i] + u * (1 - u) ** 2 * h * m[i]
               + u * u * (3 - 2 * u) * y[i + 1] + u * u * (u - 1) * h * m[i + 1])
    return float(out[0]) if flat else out
