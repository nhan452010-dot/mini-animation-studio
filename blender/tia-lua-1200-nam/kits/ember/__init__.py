"""Fine clinker, loose ash and convection around the shared coal."""

import cv2
import numba as nb
import numpy as np

from . import api


@nb.njit(cache=True)
def _clinker(rgb, depths, eye, axes, focal, radius, cx, cy, span, t):
    # Sample pores in the rotating material frame, even as the camera backs away.
    angle = 4 * np.pi * t / api.LOOP
    c, s = np.cos(angle), np.sin(angle)
    h, w = depths.shape
    for j in range(max(0, int(cy - span)), min(h, int(cy + span + 1))):
        for i in range(max(0, int(cx - span)), min(w, int(cx + span + 1))):
            d = depths[j, i] / radius
            if not np.isfinite(d):
                continue
            u, v = (i + 0.5 - w / 2) / focal, (h / 2 - j - 0.5) / focal
            p = eye + d * (axes[0] * u + axes[1] * v + axes[2])
            if abs(p @ p - 1) > 0.18:
                continue
            x, y, z = c * p[0] + s * p[1], c * p[1] - s * p[0], p[2]
            field = api._fbm(5 * x, 5 * y, 5 * z, 81, 5)
            grit = api._fbm(85 * x, 85 * y, 85 * z, 92, 3)
            soot = api._fbm(27 * x, 36 * y, 46 * z, 3, 4)
            flicker = np.sin(2 * np.pi * t + 9 * field)
            heat = np.exp(5 * (field - 0.47) + 5 * (grit - 0.5) + 4 * (soot - 0.5) + 0.36 * flicker)
            ash = 0.18 * max(0.0, grit - 0.32) ** 2 * (1.35 - soot)
            rgb[j, i, 0] = rgb[j, i, 0] * heat * 1.8 + ash
            rgb[j, i, 1] = rgb[j, i, 1] * heat * (0.49 + 0.25 * min(6.0, heat)) + ash * 0.28
            rgb[j, i, 2] = rgb[j, i, 2] * heat * (0.5 + 0.46 * min(6.0, heat)) + ash * 0.12


def draw(hdr, z, cam, at, r, t, kelvin=1900.0, tint=(1.0, 1.0, 1.0), power=1.0, light=(0.0, 0.0, 0.0), sun=(0.0, 0.0, 1.0)):
    t %= api.LOOP
    # Twenty whole heartbeats rotate both the crust and the pores together
    # without shifting the heat pulse or the drift of the loose ash.
    phase = t + 20
    api.draw(hdr, z, cam, at, r, phase, kelvin, tint, power, light, sun)
    h, w = z.shape
    cx, cy, d = cam.project(at, (w, h))
    if d <= 1.1 * r or kelvin >= 3000 or power <= 0:
        return
    f = cam.focal(h)
    span = r * f / d
    axes = np.stack((cam.right, cam.up, cam.forward))
    _clinker(hdr, z, (cam.pos - at) / r, axes, f, r, cx, cy, span * 1.14, phase)
    if span < 12:
        return

    # The air carries a few tumbling, still incandescent fragments off the limb.
    rng = np.random.default_rng(432)
    for phase, a, spin, speed, size in rng.random((96, 5)):
        age = (t + phase * 4) % 4
        if age >= 1:
            continue
        theta = a * 2 * np.pi
        x = cx + span * ((1 + age * speed) * np.cos(theta) + 0.15 * age * np.sin(7 * age + theta))
        y = cy - span * (np.sin(theta) + age * (0.25 + 1.4 * spin))
        b = 11 * age + spin * 15
        q = span * (0.004 + 0.026 * size**4)
        corners = np.array([[-1, 0], [-0.5, -0.52], [0.6, -0.25], [1, 0.3], [-0.2, 0.15]])
        poly = [x, y] + q * corners @ [[np.cos(b), np.sin(b)], [-np.sin(b), np.cos(b)]]
        col = np.array(tint) * [1, 0.17 + 0.24 * (1 - age), 0.03] * min(1.0, (span - 12) / 25) * power * (1 - age) ** 3 * (0.3 + 36 * speed**6)
        if 0 <= x < w and 0 <= y < h and z[int(y), int(x)] > d:
            cv2.fillConvexPoly(hdr, np.int32(poly * 16), tuple(col), shift=4)
            cv2.fillConvexPoly(z, np.int32(poly * 16), float(d - r * (0.45 + spin)), shift=4)
