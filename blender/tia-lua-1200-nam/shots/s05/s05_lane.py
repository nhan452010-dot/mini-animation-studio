"""Trace each bay from the moving lens. The parallel walls and repeated gates
let us walk the ray in lane order without building an acceleration tree."""

import math
import numba as nb
import numpy as np

from kits import world


@nb.njit(cache=True, inline="always")
def hash2(x, y):
    k = (int(x) * 374761393 + int(y) * 668265263) & 0xFFFFFFFF
    k = ((k ^ (k >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((k ^ (k >> 16)) & 0xFFFF) / 65535


@nb.njit(cache=True)
def noise(x, y):
    i, j = math.floor(x), math.floor(y)
    a, b = x - i, y - j
    a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
    return (1 - b) * ((1 - a) * hash2(i, j) + a * hash2(i + 1, j)) + b * ((1 - a) * hash2(i, j + 1) + a * hash2(i + 1, j + 1)) - 0.5


@nb.njit(cache=True)
def stone(x, y):
    # Setts dip into chipped joints. Broad puddles break up on the stone grain.
    warp = noise(x * 26, y * 26) * 0.009
    u = (y + warp) / 0.355
    v = (x + warp) / 0.69 + 0.5 * (math.floor(u) % 2)
    i, j = math.floor(u), math.floor(v)
    dye = hash2(i, j)
    a, b = u - i - 0.5, v - j - 0.5
    edge = min((0.5 - abs(a)) * 0.355, (0.5 - abs(b)) * 0.69)
    joint = min(1.0, max(0.075, edge * 78))
    coarse = noise(4 * x, 4 * y)
    fine = noise(127 * x, 127 * y)
    value = (0.028 + 0.048 * dye + 0.023 * coarse + 0.02 * fine) * joint
    wet = max(0.03, min(0.95, 0.43 + 1.3 * coarse + warp * 55 + 0.3 * fine))
    nx = 0.063 * noise(x * 52, y * 52) + 0.058 * fine
    ny = 0.047 * noise(52 * x + 9, 52 * y) + 0.028 * warp
    if edge < 0.016:
        if abs(b) * 0.69 - 0.345 > abs(a) * 0.355 - 0.1775:
            nx += b * (1 - joint)
        else:
            ny += a * (1 - joint)
    return value, nx, ny, wet * joint


@nb.njit(cache=True)
def surface(y, z, side):
    bay = math.floor(y / 3)
    u = y - 3 * bay - 1.5
    a = abs(u)
    seed = hash2(bay, side)
    knot = noise(y * 4, z * 0.97)
    p = 46 * y + knot * 1.25
    grain = noise(p, z * 2) + 0.54 * noise(3 * p, z * 4)
    wood = (0.65 + 0.41 * grain + 0.19 * knot + 0.24 * seed) * (0.52 if y % 0.157 < 0.006 else 1.0)
    if z < 0.21:
        f = 0.042 + 0.025 * noise(y * 32, z * 32)
        return f, f * 0.86, f * 0.74, 0.0
    if a < 0.92 and z < 2.53:
        # Paper doors. The wide rails carry a narrow double border.
        if 0.62 < z < 2.31 and a > 0.047 and a < 0.855:
            rim = min(z - 0.62, 2.31 - z, 0.855 - a, a - 0.047)
            if rim > 0.038 and abs((a + 0.022) % 0.177 - 0.0885) > 0.011 and abs((z - 0.12) % 0.261 - 0.13) > 0.012:
                if rim > 0.087 or (0.05 < rim < 0.067):
                    shade = 0.25 + 0.63 * seed + 0.23 * noise(y * 2, z * 2) + 0.1 * noise(98 * y, 98 * z)
                    light = (0.079 + 0.41 * math.exp(-((z - 1.41) ** 2 + u * u) * 2.0)) * shade
                    # Vary the screens with bamboo shadows behind oiled paper.
                    cane = abs((y + 0.19 * z + 0.067 * math.sin(4 * z + bay)) % 0.51 - 0.255)
                    if seed < 0.46:
                        light *= 0.39 + 0.61 * min(1.0, cane * 11)
                    if seed < 0.15:
                        light *= 0.18
                    return 0.22, 0.116, 0.047, light
        if 0.11 < z < 0.57 and a > 0.12 and a < 0.77:
            wood *= 0.61
        if abs(a - 0.095) < 0.03 and abs(z - 1.2) < 0.047:
            return 0.37, 0.173, 0.041, 0.0
    elif z < 2.56:
        wood *= 0.62
    if z > 2.58 and z % 0.115 < 0.046:
        wood *= 0.28
    return 0.156 * wood, 0.046 * wood, 0.017 * wood, 0.0


@nb.njit(cache=True)
def ray(ox, oy, oz, dx, dy, dz, lights):
    side = 1 if dx > 0 else -1
    t = (side * 2.12 - ox) / dx if abs(dx) > 1.0e-8 else 1000.0
    kind = 1
    if dz < 0 and -oz / dz < t:
        t, kind = -oz / dz, 0
    if dz > 0 and (4.33 - oz) / dz < t:
        t, kind = (4.33 - oz) / dz, 2
    if dy > 0 and (21.0 - oy) / dy < t:
        t, kind = (21.0 - oy) / dy, 2
    # Deep reveals at the doors, eaves and granite footings.
    if abs(dx) > 1e-6:
        for i in range(4):
            d = (side * (1.79 + 0.087 * i) - ox) / dx
            if not 0 < d < t:
                continue
            y, z = oy + dy * d, oz + dz * d
            u = abs(y % 3 - 1.5)
            if (
                (i == 0 and (z < 0.105 or u > 1.37 or z > 3.14))
                or (i == 1 and (z < 0.17 or 2.73 < z < 2.94 or u > 1.32))
                or (i == 2 and u > 0.94)
                or (i == 3 and (u > 0.872 or z > 2.37))
            ):
                t, kind = d, 3
    # Each cross lane plane holds a beam, a sagging split cloth and two ribbed lanterns.
    if abs(dy) > 1e-7:
        step = 1 if dy > 0 else -1
        first = math.floor((oy - 0.07) / 3)
        for i in range(13):
            k = first + (i + 1 if step == 1 else -i)
            d = (3 * k + 0.07 - oy) / dy
            if (d - t) * abs(dy) > 0.49:
                break
            x, z = ox + dx * d, oz + dz * d
            a = abs(x)
            if 0 < d < t and a < 1.92:
                if 3.02 < z < 3.32 or (a > 1.28 and 2.93 - 0.28 * (a - 1.28) < z < 3.1):
                    t, kind = d, 2
                elif 2.61 + 0.105 * x * x + 0.024 * math.cos(24 * x + k) + 0.035 * math.cos(11 * x) < z < 3.03 and a < 1.74:
                    t, kind = d, 4
                elif abs(a - 1.46) < 0.014 and 1.84 < z < 3:
                    t, kind = d, 2
            if abs(dx / dy) < 1.5 and (a < 0.33 or a > 3.1 or z < 0.52 or z > 4.5):
                continue
            # Intersect an ellipsoid. Bands and tassel follow the same centre.
            lx, ly, lz = math.copysign(1.46, x), k * 3 - 0.17, 2.37 + 0.12 * hash2(k, int(math.copysign(1, x)))
            ax, ay, az = ox - lx, oy - ly, (oz - lz) * 0.76
            aa = dx * dx + dy * dy + dz * dz * 0.5776
            bb = ax * dx + ay * dy + az * dz * 0.76
            det = bb * bb - aa * (ax * ax + ay * ay + az * az - 0.039)
            if det > 0:
                near = (-bb - math.sqrt(det)) / aa
                if 0 < near < t:
                    t, kind = near, 5
                    belt = (oz + t * dz - lz) / 0.26
                    rim = math.sqrt(det / aa) / 0.198
    x, y, z = ox + dx * t, oy + dy * t, oz + dz * t
    emit, nx, ny, nz, wet = 0.0, 0.0, 0.0, 0.0, 0.0
    if kind == 0:
        r, nx, ny, wet = stone(x, y)
        g, b, nz = r * 0.94, r * 0.88, 1.0
    elif kind == 1:
        r, g, b, emit = surface(y, z, side)
        nx = -side
    elif kind == 5:
        light = (0.135 + 1.83 * rim**2) * (1 - 0.8 * belt * belt)
        light *= 0.79 + 0.17 * math.cos(belt * 82) + 0.12 * noise(116 * x, z * 33)
        if abs(belt) > 0.86:
            light = 0.012
        elif (belt * 14) % 1 < 0.127:
            light *= 0.28
        return light, light * (0.028 + 0.21 * rim**3), light * 0.012, t
    elif kind == 4:
        fold = 0.69 + 0.21 * math.cos(30 * x) + 0.22 * math.sin(15 * x + 3 * z)
        hem = z - (2.61 + 0.105 * x * x + 0.024 * math.cos(24 * x + round(y / 3)) + 0.035 * math.cos(11 * x))
        r, g, b, ny = 0.52 * fold, 0.014 * fold, 0.004 * fold, -1.0
        if 0.018 < hem < 0.032:
            g, b = 0.18 * fold, 0.045 * fold
    else:
        knot = 0.68 + 0.41 * noise((x + y) * 42, z * 3) + 0.12 * noise(y * 12, z * 70)
        r, g, b = 0.183 * knot, 0.028 * knot, 0.007 * knot
        if kind == 3:
            nx = -side
            if z < 0.165 or 2.65 < z < 2.75:
                r, g, b = 0.092, 0.062, 0.037
            elif 0.19 < z < 0.216 or 2.77 < z < 2.79:
                r, g, b = 0.32, 0.11, 0.02
        else:
            ny, nz = -0.8, -0.6
    R, G, B = r * 0.012 + emit, g * 0.011 + emit * 0.36, b * 0.016 + emit * 0.115
    inv = 1.0 / math.sqrt(dx * dx + dy * dy + dz * dz)
    if kind == 0:
        # Glancing reflections of the glowing door panels, broken by wet joints.
        vx = dx - 2 * nx * (dz + nx * dx + ny * dy)
        vy = dy - 2 * ny * (dz + nx * dx + ny * dy)
        vz = dz - 2 * (dz + nx * dx + ny * dy)
        if abs(vx) > 0.0001:
            reach = (math.copysign(2.12, vx) - x) / vx
            ry, rz = y + reach * vy, reach * vz
            panel = max(0.0, 1 - abs(ry % 3 - 1.5)) * max(0.0, 1 - abs(rz - 1.45))
            reflection = 0.29 * panel * wet * wet * (0.36 + hash2(math.floor(ry / 3), side))
            R, G, B = R + reflection, G + reflection * 0.35, B + reflection * 0.086
    for j in range(len(lights)):
        u, v, w = lights[j, 0] - x, lights[j, 1] - y, lights[j, 2] - z
        d2 = u * u + v * v + w * w + 0.038
        h = 1.0 / math.sqrt(d2)
        c = max(0.025, (nx * u + ny * v + nz * w) * h)
        diffuse = 0.318 * c / d2
        spec = 0.0
        if kind == 0:
            # Angular lobe around the reflected ray, broadened by rain and chips.
            ux, uy, uz = u * h - dx * inv, v * h - dy * inv, w * h - dz * inv
            nh = (nx * ux + ny * uy + uz) / math.sqrt((1 + nx * nx + ny * ny) * (ux * ux + uy * uy + uz * uz) + 1e-12)
            rough = 0.0017 + 0.029 * (1 - wet) ** 3
            fresnel = 0.035 + 0.55 * (1 - min(1.0, abs(dz * inv))) ** 5
            spec = wet * fresnel * rough * 0.22 / (d2 * (1 - nh * nh + rough) ** 2)
        R += (r * diffuse + spec) * lights[j, 3]
        G += (g * diffuse + spec) * lights[j, 4]
        B += (b * diffuse + spec) * lights[j, 5]
    if kind == 0 or kind == 1:
        contact = 1.0 - 0.69 * math.exp(-min(abs(z) if kind == 1 else abs(1.78 - abs(x)), 1.0) * 11.0)
        R, G, B = R * contact, G * contact, B * contact
    return R, G, B, t


@nb.njit(cache=True, parallel=True)
def render(w, h, eye, basis, f, lights):
    hdr = np.empty((h, w, 3), np.float32)
    depth = np.empty((h, w), np.float32)
    for y in nb.prange(h):
        for x in range(w):
            a, b = (x + 0.5 - w * 0.5) / f, (h * 0.5 - y - 0.5) / f
            dx = basis[2, 0] + basis[0, 0] * a + basis[1, 0] * b
            dy = basis[2, 1] + basis[0, 1] * a + basis[1, 1] * b
            dz = basis[2, 2] + basis[0, 2] * a + basis[1, 2] * b
            hdr[y, x, 0], hdr[y, x, 1], hdr[y, x, 2], depth[y, x] = ray(eye[0], eye[1], eye[2], dx, dy, dz, lights)
    return hdr, depth


def traced(cam, size, fire):
    gate = round(cam.pos[1] / 3)
    lights = [[*li.pos, *li.rgb] for li in fire] + [[s * 1.46, 3 * i - 0.17, 2.43, 0.79, 0.154, 0.025] for i in range(gate - 1, gate + 4) for s in (-1, 1)]
    hdr, z = render(*size, cam.pos, np.array([cam.right, cam.up, cam.forward]), cam.focal(size[1]), np.array(lights))
    return world.View(hdr, z, np.zeros_like(z), np.zeros_like(z))
