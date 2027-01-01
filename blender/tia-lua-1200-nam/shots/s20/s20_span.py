"""Primary rays and river reflections for the two split crowns and their stays."""

from functools import lru_cache

import numba as nb
import numpy as np

from kits import world

BANK, GLASS, ROAD, STONE, STEEL, STAY = range(6)


@lru_cache(1)
def bridge():
    objects = []

    def box(centre, size, kind):
        half = np.array(size) * .5
        objects.append([*(centre - half), *(centre + half), kind, *centre, 0., 0., 0., 0., 0.])

    def tube(a, b, radius, kind):
        axis = np.subtract(b, a)
        length = np.linalg.norm(axis)
        objects.append([*(np.minimum(a, b) - radius), *(np.maximum(a, b) + radius), kind, *a, *(axis / length), length, radius])

    box((0, 0, 30.5), (840, 27, 3), ROAD)
    for x in (-92, 92):
        for side in (-1, 1):
            y = side * 13
            box((x, y, 32), (5, 5, 64), STONE)
            tube((x, y, 60), (x, 39 * side, 130), 2.4, STONE)
            for way in (-1, 1):
                for k in range(1, 11):
                    h = 86 + 4 * k
                    top = (x, side * (13 + 26 * (h - 60) / 70), h)
                    foot = (x + way * (8.4 * k + (4 if k == 10 else 0)), y, 32)
                    tube(top, foot, .24, STAY)
        box((x, 0, 62), (4, 28, 4), STONE)
        box((x, 0, 92), (3, 50, 3), STONE)

    rng = np.random.default_rng(61)
    for side in (-1, 1):
        box((side * 650, 400, 1), (1000, 1800, 4), BANK)
        for i in range(340):
            x, y = side * (176 + rng.uniform() ** 1.5 * 550), rng.uniform(-330, 1250)
            h = rng.uniform(15, 47) + (rng.uniform(45, 120) if rng.random() < .15 else 0)
            box((x, y, 3 + h/2), (*rng.uniform(15, 32, 2), h), GLASS)
    return tree(np.array(objects))


def tree(objects):
    """Depth-first BVH. A miss skips the whole branch without a per-ray stack."""
    rows = []

    def branch(items):
        start = len(rows)
        rows.append(None)
        lo, hi = items[:, :3].min(0), items[:, 3:6].max(0)
        if len(items) == 1:
            rows[start] = [*items[0], start + 1]
        else:
            axis = (hi - lo).argmax()
            order = (items[:, axis] + items[:, axis + 3]).argsort()
            for group in np.array_split(items[order], 2):
                branch(group)
            rows[start] = [*lo, *hi, -1., *np.zeros(8), len(rows)]

    branch(objects)
    return np.array(rows)


@nb.njit(cache=True)
def hit(nodes, ox, oy, oz, dx, dy, dz, limit):
    ix, iy, iz = 1 / (dx + 1e-20), 1 / (dy + 1e-20), 1 / (dz + 1e-20)
    index, best = 0, -1
    nx = ny = nz = 0.
    while index < len(nodes):
        j = index
        p = nodes[j]
        index = int(p[15])
        xa, xb = (p[0] - ox) * ix, (p[3] - ox) * ix
        ya, yb = (p[1] - oy) * iy, (p[4] - oy) * iy
        za, zb = (p[2] - oz) * iz, (p[5] - oz) * iz
        a, b, c = min(xa, xb), min(ya, yb), min(za, zb)
        near = max(a, b, c)
        if near >= limit or min(max(xa, xb), max(ya, yb), max(za, zb)) < max(near, 0.):
            continue
        if p[6] < 0:
            index = j + 1
            continue
        if p[14] > 0:
            u, v, w = ox - p[7], oy - p[8], oz - p[9]
            m, n = u*p[10] + v*p[11] + w*p[12], dx*p[10] + dy*p[11] + dz*p[12]
            aa = dx*dx + dy*dy + dz*dz - n*n
            bb = u*dx + v*dy + w*dz - m*n
            disc = bb*bb - aa*(u*u + v*v + w*w - m*m - p[14]**2)
            if disc < 0 or aa <= 0:
                continue
            near = (-bb - np.sqrt(disc)) / aa
            along = m + near*n
            if near <= 0 or near >= limit or not 0 <= along <= p[13]:
                continue
            nx = (u + near*dx - along*p[10]) / p[14]
            ny = (v + near*dy - along*p[11]) / p[14]
            nz = (w + near*dz - along*p[12]) / p[14]
        else:
            nx = -np.sign(dx) if near == a else 0.
            ny = -np.sign(dy) if near == b else 0.
            nz = -np.sign(dz) if near == c else 0.
        limit, best = near, j
    return best, limit, nx, ny, nz


@nb.njit(cache=True, parallel=True)
def trace(nodes, origin, basis, focal, width, height, lamps, ambient):
    hdr = np.zeros((height, width, 3), np.float32)
    depth = np.full((height, width), np.inf, np.float32)
    sky = np.zeros_like(depth)
    wet = np.zeros_like(depth)
    ox, oy, oz = origin
    for j in nb.prange(height):
        for i in range(width):
            a, b = (i + .5 - width/2) / focal, (height/2 - j - .5) / focal
            dx = basis[2, 0] + a*basis[0, 0] + b*basis[1, 0]
            dy = basis[2, 1] + a*basis[0, 1] + b*basis[1, 1]
            dz = basis[2, 2] + a*basis[0, 2] + b*basis[1, 2]
            water = -oz / dz if dz < 0 else np.inf
            k, t, nx, ny, nz = hit(nodes, ox, oy, oz, dx, dy, dz, water)
            depth[j, i] = t
            if k < 0 and water < np.inf:
                wet[j, i] = 1
                k, t, nx, ny, nz = hit(nodes, ox+dx*water, oy+dy*water, .001, dx, dy, -dz, np.inf)
            if k < 0:
                sky[j, i] = 1
            else:
                if wet[j, i]:
                    t += water
                x, y, z = ox+t*dx, oy+t*dy, abs(oz+t*dz)
                kind = int(nodes[k, 6])
                under = abs(y) < 14 and z <= 29.01 and abs(x) < 90
                albedo = (.06, .045, .07, .28, .13, .46)[kind]
                for channel in range(3):
                    hdr[j,i,channel] = 0 if under else ambient[channel]*albedo
                for light in lamps:
                    if under and light[2] > 29:
                        continue
                    u, v, w = light[0]-x, light[1]-y, light[2]-z
                    d2 = u*u + v*v + w*w + light[6]
                    dot = (nx*u + ny*v + nz*w) / np.sqrt(d2)
                    amount = albedo * max(dot, .035) / (np.pi * d2)
                    for channel in range(3):
                        hdr[j,i,channel] += light[channel+3]*amount
    return hdr, depth, sky, wet


def traced(cam, size, lights, look):
    basis = np.stack([cam.right, cam.up, cam.forward])
    lamps = np.array([[*li.pos, *(li.rgb * look["lightGain"]), li.size**2] for li in lights]).reshape(-1, 7)
    return world.View(*trace(bridge(), cam.pos, basis, cam.focal(size[1]), *size, lamps, np.array(look["ambient"])))
