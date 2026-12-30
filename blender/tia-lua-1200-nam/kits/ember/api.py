"""Ember kit: the one lump of glowing charcoal, seen close (S01, S22, S28). Version 0 already looks like a burning planet; card B2 makes it perfect.
The name `draw`, its arguments and the loop are frozen.

    draw(hdr, z, cam, at, r, t, kelvin=1900, tint=(1, 1, 1), power=1.0, light=(0, 0, 0), sun=(0, 0, 1))

paints the ember into a linear picture hdr (h, w, 3) with depth z (h, w), hidden by what is nearer. at: middle (m), r: radius (m), kelvin: heat of the cracks,
tint: colour on top of it (the future turns it blue), power: brightness, light and sun: the little light that falls on the ash from outside, and where it comes from.
The body turns twice in 116 seconds and breathes with the heart (60 a minute), so second 116 is second 0. Cracks belong to the body: nothing swims.
"""
from functools import lru_cache

import numba as nb
import numpy as np

from kits.pyro.palette import black_body

LOOP = 116.0
W, H = 2048, 1024                                                     # the skin as a map: longitude, latitude


@nb.njit(cache=True)
def _rand(x, y, z, k):
    n = (x * 73856093) ^ (y * 19349663) ^ (z * 83492791) ^ (k * 26544357)
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 15)) * 2246822519) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF) / 16777216.0


@nb.njit(cache=True)
def _noise(x, y, z, k):
    i, j, l = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
    u, v, w = x - i, y - j, z - l
    u, v, w = u * u * (3 - 2 * u), v * v * (3 - 2 * v), w * w * (3 - 2 * w)
    out = 0.0
    for a in range(2):
        for b in range(2):
            for c in range(2):
                out += _rand(i + a, j + b, l + c, k) * (u if a else 1 - u) * (v if b else 1 - v) * (w if c else 1 - w)
    return out


@nb.njit(cache=True)
def _fbm(x, y, z, k, octaves):
    out, amp, total = 0.0, 1.0, 0.0
    for o in range(octaves):
        out += amp * _noise(x, y, z, k + o)
        total += amp
        amp *= 0.52
        x, y, z = 2.03 * x + 7.1, 2.03 * y - 3.7, 2.03 * z + 1.9
    return out / total


@nb.njit(cache=True)
def _plates(x, y, z, k):
    """Distance to the nearest gap between the plates of the crust, and a number for the plate."""
    i, j, l = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
    near, second, who = 9.0, 9.0, 0.0
    for a in range(-1, 2):
        for b in range(-1, 2):
            for c in range(-1, 2):
                p, q, s = i + a, j + b, l + c
                d = (p + _rand(p, q, s, k) - x) ** 2 + (q + _rand(p, q, s, k + 1) - y) ** 2 + (s + _rand(p, q, s, k + 2) - z) ** 2
                if d < near:
                    near, second, who = d, near, _rand(p, q, s, k + 3)
                elif d < second:
                    second = d
    return np.sqrt(second) - np.sqrt(near), who


@nb.njit(cache=True)
def _skin(w, h):
    """height (around 0), heat 0..1, ash 0..1 for every direction."""
    out = np.empty((h, w, 3), np.float32)
    for v in range(h):
        lat = np.pi * ((v + 0.5) / h - 0.5)
        for u in range(w):
            lon = 2 * np.pi * (u + 0.5) / w
            x, y, z = np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)
            a, b, c = _fbm(3 * x, 3 * y, 3 * z, 11, 4) - 0.5, _fbm(3 * x + 9, 3 * y, 3 * z, 21, 4) - 0.5, _fbm(3 * x, 3 * y + 9, 3 * z, 31, 4) - 0.5
            gap, who = _plates(2.7 * x + 1.5 * a, 2.7 * y + 1.5 * b, 2.7 * z + 1.5 * c, 41)
            fine, _ = _plates(8.5 * x + 2.6 * a, 8.5 * y + 2.6 * b, 8.5 * z + 2.6 * c, 51)
            grain = _fbm(26 * x, 26 * y, 26 * z, 61, 4)
            large = _fbm(1.7 * x + 3, 1.7 * y - 5, 1.7 * z, 71, 3)
            crack = np.exp(-(gap / (0.030 + 0.05 * large)) ** 2)
            glow = np.exp(-gap / 0.16)
            hair = np.exp(-(fine / 0.035) ** 2) * min(1.0, max(0.0, 2.6 * large - 0.75))
            heat = 0.30 * large + 0.18 * (who - 0.5) + 0.78 * crack + 0.30 * glow + 0.34 * hair - 0.26 * (grain - 0.5) - 0.06
            out[v, u, 0] = 0.05 * (large - 0.5) + 0.055 * min(gap / 0.22, 1.0) + 0.020 * (who - 0.5) + 0.030 * (grain - 0.5) - 0.012 * hair - 0.03
            out[v, u, 1] = min(1.0, max(0.0, heat))
            out[v, u, 2] = min(1.0, max(0.0, 1.35 * grain - 0.25 + 0.4 * (who - 0.5))) * (1 - crack)
    return out


@nb.njit(cache=True)
def _look(skin, x, y, z):
    """The skin in direction (x, y, z), interpolated."""
    h, w, _ = skin.shape
    u = np.arctan2(y, x) / (2 * np.pi) * w - 0.5
    v = (np.arcsin(min(1.0, max(-1.0, z))) / np.pi + 0.5) * h - 0.5
    i, j = int(np.floor(u)), int(np.floor(v))
    a, b = u - i, v - j
    j0, j1 = min(max(j, 0), h - 1), min(max(j + 1, 0), h - 1)
    i0, i1 = i % w, (i + 1) % w
    p, q, r, s = skin[j0, i0], skin[j0, i1], skin[j1, i0], skin[j1, i1]
    f, g, k, m = (1 - a) * (1 - b), a * (1 - b), (1 - a) * b, a * b
    return p[0] * f + q[0] * g + r[0] * k + s[0] * m, p[1] * f + q[1] * g + r[1] * k + s[1] * m, p[2] * f + q[2] * g + r[2] * k + s[2] * m


@nb.njit(cache=True, fastmath=True)
def _paint(hdr, zbuf, skin, hot, box, eye, right, up, forward, f, turn, breath, light, sun, n):
    """eye: the lens in units of the radius, seen from the middle of the ember. hot: colour for heat 0..1."""
    h, w, _ = hdr.shape
    ct, st = np.cos(turn), np.sin(turn)
    for py in range(box[1], box[3]):
        for px in range(box[0], box[2]):
            red = green = blue = cover = deep = 0.0
            for k in range(n * n):
                sx, sy = ((k % n) + 0.5) / n, ((k // n) + 0.5) / n
                vx, vy = (px + sx - w / 2) / f, (h / 2 - py - sy) / f
                dx, dy, dz = forward[0] + vx * right[0] + vy * up[0], forward[1] + vx * right[1] + vy * up[1], forward[2] + vx * right[2] + vy * up[2]
                m = 1 / np.sqrt(dx * dx + dy * dy + dz * dz)
                dx, dy, dz = dx * m, dy * m, dz * m
                b = eye[0] * dx + eye[1] * dy + eye[2] * dz
                c = eye[0] ** 2 + eye[1] ** 2 + eye[2] ** 2 - 1.09 ** 2
                disc = b * b - c
                if disc <= 0:
                    continue
                s, end, hit = max(0.0, -b - np.sqrt(disc)), -b + np.sqrt(disc), False
                for _ in range(48):
                    x, y, z = eye[0] + s * dx, eye[1] + s * dy, eye[2] + s * dz
                    q = np.sqrt(x * x + y * y + z * z)
                    lx, ly, lz = (ct * x + st * y) / q, (ct * y - st * x) / q, z / q
                    up_, heat, ash = _look(skin, lx, ly, lz)
                    gap = q - 1 - up_
                    if gap < 0.0008:
                        hit = True
                        break
                    s += max(0.6 * gap, 0.0008)
                    if s > end:
                        break
                if not hit:
                    continue
                e = 0.006                                             # the slope of the skin, for the light from outside
                ax, ay, az = -ly, lx, 0.0
                k2 = 1 / max(np.sqrt(ax * ax + ay * ay), 1e-6)
                ax, ay = ax * k2, ay * k2
                bx, by, bz = ly * az - lz * ay, lz * ax - lx * az, lx * ay - ly * ax
                h1 = (_look(skin, lx + e * ax, ly + e * ay, lz + e * az)[0] - up_) / e
                h2 = (_look(skin, lx + e * bx, ly + e * by, lz + e * bz)[0] - up_) / e
                nx, ny, nz = lx - h1 * ax - h2 * bx, ly - h1 * ay - h2 * by, lz - h1 * az - h2 * bz
                nn = 1 / np.sqrt(nx * nx + ny * ny + nz * nz)
                nx, ny, nz = nx * nn, ny * nn, nz * nn
                wx, wy = ct * nx - st * ny, st * nx + ct * ny
                day = max(0.0, wx * sun[0] + wy * sun[1] + nz * sun[2])
                edge = max(0.0, -(wx * dx + wy * dy + nz * dz))
                g = min(1.0, max(0.0, heat * (0.93 + 0.07 * breath) * (1 - 0.35 * ash)))
                i = g * (hot.shape[0] - 1)
                i0 = int(i)
                i1, fr = min(i0 + 1, hot.shape[0] - 1), i - i0
                fade = 0.55 + 0.45 * edge ** 0.5                      # thin ash over the rim, seen flat
                albedo = 0.05 + 0.30 * ash
                red += fade * (hot[i0, 0] * (1 - fr) + hot[i1, 0] * fr) + albedo * day * light[0] / np.pi
                green += fade * (hot[i0, 1] * (1 - fr) + hot[i1, 1] * fr) + albedo * day * light[1] / np.pi
                blue += fade * (hot[i0, 2] * (1 - fr) + hot[i1, 2] * fr) + albedo * day * light[2] / np.pi
                cover += 1
                deep += s * (dx * forward[0] + dy * forward[1] + dz * forward[2])
            if cover:
                d = deep / cover
                if d < zbuf[py, px]:
                    a = cover / (n * n)
                    hdr[py, px, 0] = hdr[py, px, 0] * (1 - a) + red / (n * n)
                    hdr[py, px, 1] = hdr[py, px, 1] * (1 - a) + green / (n * n)
                    hdr[py, px, 2] = hdr[py, px, 2] * (1 - a) + blue / (n * n)
                    if a > 0.5:
                        zbuf[py, px] = d


@lru_cache(1)
def skin() -> np.ndarray:
    return _skin(W, H)


def draw(hdr, z, cam, at, r, t, kelvin=1900.0, tint=(1.0, 1.0, 1.0), power=1.0, light=(0.0, 0.0, 0.0), sun=(0.0, 0.0, 1.0)) -> None:
    h, w = hdr.shape[:2]
    at, f = np.asarray(at, float), cam.focal(h)
    x, y, d = (float(v) for v in cam.project(at, (w, h)))
    if d <= 1.1 * r:
        return
    reach = 1.1 * r * f / np.sqrt(max(d * d - (1.1 * r) ** 2, 1e-12)) * 1.15 + 2
    box = np.array([max(int(x - reach), 0), max(int(y - reach), 0), min(int(x + reach) + 1, w), min(int(y + reach) + 1, h)])
    if box[0] >= box[2] or box[1] >= box[3]:
        return
    heat = np.linspace(0, 1, 256)
    red = np.stack([np.ones(256), 0.22 + 1.05 * heat, 0.05 + 0.45 * heat], 1)      # dull heat is deep red, only the cracks reach gold and white
    red = 1 + (red - 1) * min(max((4500 - kelvin) / 2000, 0), 1)                  # the cold light of the future keeps its own colour
    hot = black_body(kelvin * (0.62 + 0.50 * heat)) * red * (0.004 + 0.07 * heat + 9.0 * heat ** 4.2)[:, None] * np.asarray(tint, float) * power
    turn, breath = 2 * np.pi * 2 * t / LOOP, np.sin(2 * np.pi * LOOP * t / LOOP)
    near = z / r                                                      # everything below is measured in radii of the ember
    sun = np.asarray(sun, float) / max(np.linalg.norm(sun), 1e-9)
    n = 3 if reach < 60 else 2
    _paint(hdr, near, skin(), hot, box, (cam.pos - at) / r, np.asarray(cam.right, float), np.asarray(cam.up, float), np.asarray(cam.forward, float),
           f, turn, breath, np.asarray(light, float), sun, n)
    z[...] = near * r
