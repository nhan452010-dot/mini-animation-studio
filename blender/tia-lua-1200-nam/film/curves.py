"""Smooth curves through keys, for scalars and vectors. `sample`: monotone cubic (PCHIP), nothing overshoots a key.
`glide`: natural cubic spline, speed AND acceleration run on through every key. For a camera that flies: no jerk, but it may swing a little past a key."""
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


def glide(times, values, t):
    """Value at t on the natural spline through the keys; before the first and after the last key the end values are kept."""
    x, y = np.asarray(times, float), np.asarray(values, float)
    if len(x) < 3 or t <= x[0] or t >= x[-1]:
        return sample(times, values, t)
    flat = y.ndim == 1
    y = y[:, None] if flat else y
    h = np.diff(x)
    a = np.eye(len(x))
    b = np.zeros_like(y)
    for i in range(1, len(x) - 1):
        a[i, i - 1:i + 2] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]
        b[i] = 6 * ((y[i + 1] - y[i]) / h[i] - (y[i] - y[i - 1]) / h[i - 1])
    bend = np.linalg.solve(a, b)
    i = int(np.searchsorted(x, t, side="right") - 1)
    p, q, d = x[i + 1] - t, t - x[i], h[i]
    out = (bend[i] * p ** 3 + bend[i + 1] * q ** 3) / (6 * d) + (y[i] / d - bend[i] * d / 6) * p + (y[i + 1] / d - bend[i + 1] * d / 6) * q
    return float(out[0]) if flat else out
