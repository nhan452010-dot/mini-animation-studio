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


def filaments(age, u, tilt, azimuth, phase):
    """Angles at the root open first. A curl travels down the free end, then the current takes it."""
    wave = phase + 1.5 * age
    theta = tilt * (0.51 + 0.92 * u**1.55) + 0.077 * np.sin(6 * u + wave) + 0.018 * np.sin(16 * u - wave)
    twist = azimuth + 0.30 * np.sin(3 * u + phase) + 0.065 * np.sin(9 * u - wave)
    tremor = u**7 * (0.009 * np.sin(29 * u + phase + age * 9) + 0.004 * np.cos(40 * u - wave))
    tremor += u**3 * (0.003 * np.sin(42 * u + wave) + 0.0016 * np.cos(69 * u - 2 * wave))
    span = u * np.sin(theta)
    return np.stack([span * np.cos(twist) + tremor, span * np.sin(twist), 0.92 * u * np.cos(theta) + tremor], -1)


def light(u, phase, age, colour):
    # Slight variations of current are fixed to the fibre. A travelling crest catches at the tip.
    vein = 0.61 + 0.25 * np.sin(21 * u + phase) + 0.12 * np.cos(53 * u + 3 * phase)
    crest = 0.4 + 0.75 * np.exp(-(((u - 0.55 - 0.34 * np.sin(phase + age * 2)) / 0.21) ** 2))
    pearl = np.array([1.0, 0.92, 0.79])
    dye = colour + (pearl - colour) * (u[..., None] ** 3 * 0.73)
    vein *= (1 + 0.29 * np.sin(117 * u + 5 * phase)) * (0.12 + 0.88 * np.minimum(u * 12, 1))
    vein += 0.56 * np.exp(-(((u - 1) / 0.013) ** 2))
    return dye * (vein * crest)[..., None]
