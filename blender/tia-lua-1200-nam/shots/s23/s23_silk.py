"""Light along a growing capillary. Integrate along its length, even at grazing angles."""

import numba as nb
import numpy as np


@nb.njit(cache=True, fastmath=True)
def expose(hdr, depth, x, y, z, energy, tips):
    """An additive subpixel line integral. Weight by arc length, so joints neither darken nor burn."""
    h, w = depth.shape
    scale = h / 1080
    for i in range(len(x)):
        for j in range(1, x.shape[1] + 1):
            end = j == x.shape[1]
            a, b = j - 1, j - int(end)
            if min(z[i, a], z[i, b]) <= 0.025:
                continue
            x0, y0 = x[i, a] - 0.5, y[i, a] - 0.5
            dx, dy = x[i, b] - x[i, a], y[i, b] - y[i, a]
            if max(x0, x0 + dx) < -6 or min(x0, x0 + dx) > w + 5 or max(y0, y0 + dy) < -6 or min(y0, y0 + dy) > h + 5:
                continue
            length = np.sqrt(dx * dx + dy * dy)
            steps = int(length * 1.55) + 1
            sigma = 0.44 if not end else 0.52 + 0.24 * scale
            r = 3 * sigma
            gain = (scale**2 * tips[i] if end else length / steps * scale) / (2 * np.pi * sigma * sigma)
            for k in range(steps):
                f = (k + 0.5) / steps
                px, py = x0 + f * dx, y0 + f * dy
                d = z[i, a] * (1 - f) + z[i, b] * f
                fade = min(1.0, max(0.0, (d - 0.025) * 5))
                for v in range(max(0, int(np.ceil(py - r))), min(h, int(py + r) + 1)):
                    for u in range(max(0, int(np.ceil(px - r))), min(w, int(px + r) + 1)):
                        if d > depth[v, u]:
                            continue
                        q = gain * fade * np.exp(-0.5 * ((u - px) ** 2 + (v - py) ** 2) / sigma**2)
                        for c in range(3):
                            hdr[v, u, c] += q * ((1 - f) * energy[i, a, c] + f * energy[i, b, c])
