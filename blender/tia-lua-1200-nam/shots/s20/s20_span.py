"""Primary rays and river reflections for the two split crowns and their stays."""

from functools import lru_cache

import cv2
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

    for side in (-1, 1):
        box((0, 12.3*side, 32.45), (835, .45, .9), STEEL)
        for x in range(-408, 409, 12):
            box((x, 12.3*side, 33.06), (.72, .56, .36), STEEL)
        for y in (-7, 7):
            box((side*43, y, 28.4), (89, .65, 1.2), STEEL)
    for x in range(-84, 85, 7):
        box((x, 0, 28.8), (.44, 26, .52), STEEL)
    rng = np.random.default_rng(61)
    for side in (-1, 1):
        box((side * 650, 400, 1), (1000, 1800, 4), BANK)
        for i in range(340):
            x, y = side * (176 + rng.uniform() ** 1.5 * 550), rng.uniform(-330, 1250)
            h = rng.uniform(15, 47) + (rng.uniform(45, 120) if rng.random() < .15 else 0)
            w, d = rng.uniform(15, 32, 2)
            if abs(y) > d/2 + 17 or abs(x) > 440:
                box((x, y, 3 + h/2), (w, d, h), GLASS)
                if h > 54:
                    box((x, y, h+6), (w*.75, d*.65, 6.), GLASS)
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


@nb.njit(cache=True)
def hash2(x, y):
    k = int(x)*78563 + int(y)*974693
    k = ((k ^ (k >> 16)) * 73244475) & 0xffffffff
    return ((k ^ (k >> 15)) & 65535) / 65536.


@nb.njit(cache=True)
def surface(p, x, y, z, nx, ny, nz, dx, dy, dz, lamps, ambient):
    kind = int(p[6])
    under = abs(y) < 14 and z <= 29.01 and abs(x) < 90
    a = (.05, .052, .045, .22, .11, .35)[kind]
    r = g = b = shine = 0.
    if kind == GLASS and nz == 0:
        # Mullions, intermittent occupied floors and corner strips of reflected sky.
        u = (x-p[7]) if nx == 0 else (y-p[8])
        seed = int(p[7]*157 + p[8])
        row, col = int(z/3.38), int(np.floor(u/2.8))
        a *= .54 + .5*hash2(col, seed)
        if .1 < (u/2.8)%1 < .87 and .25 < (z/3.38)%1 < .82:
            room = hash2(seed+row, col)
            tint = hash2(col+seed, row)
            if room < .16 + .3*hash2(seed, row//3):
                light = .03 + .68*hash2(seed + col, row+512)**4
                if .7*hash2(seed, 13) + .3*tint < .44:
                    r, g, b = light*.4, light*.68, light
                else:
                    r, g, b = light, light*(.47 + .38*tint), light*(.2 + .38*tint)
            elif hash2(seed, 2) > .85:
                b, g = .026, .01
        else:
            a *= .55
        shine = .06
    elif kind == BANK and abs(x) < 152:
        edge = max(0., 1-abs((y%14)-7)/1.2) * (.1 + .6*hash2(np.floor(y/14), int(np.sign(x))))
        r, g, b = edge, edge*.48, edge*.14
    elif kind == STAY:
        # Amber grazes one side of the sheathing from the sockets below.
        rim = .06 + .37 * (.5 + .5*ny)**2
        groove = ((z + .08*np.arctan2(ny,nx)) % .65) < .07
        if groove:
            rim *= .53
        r, g, b = rim, .48*rim, .13*rim
        shine = .07
    elif kind == STONE:
        a *= (.68 + .29*hash2(np.floor(x*4+y*3),int(z*7)) + .11*np.sin(2.1*z))
        if z % 3.6 < .085:
            a *= .45
        if z > 60:
            stripe = max(0., 1 - abs(nx)/.31)
            r, g, b = .012*stripe, .08*stripe, .16*stripe
    elif kind == ROAD and nz > .5:
        puddle = np.sin(.72*x+.8*y) + .6*np.sin(3*y-.35*x) + .1*np.sin(5*x+y)
        shine = .03 + .12*max(0., puddle)
        a *= .75 + .44*hash2(int(x*31),int(y*32))
        if abs(y) < .14 or abs(y) > 11 or (x%9 < 4.8 and abs(y)%3.6 < .17):
            a *= 6
        edge = max(0., 1-abs(x%12-6)*.7)
        r, g, b = .07*edge, .033*edge, .012*edge
    elif kind == ROAD:
        if nz < 0:
            # Recessed joints, dark seams and stains in the cast soffit.
            a = .068 + .025*hash2(np.floor(x/3.5), np.floor(y/2))
            a *= .75 + .35*hash2(np.floor(x*6), np.floor(y*9))
            if x%3.5 < .08 or y%2 < .05:
                a *= .28
        else:
            a = .16 if z%1 > .09 else .04
    elif kind == STEEL and z > 32.8:
        r, g, b = 2.9, 1.48, .53
    if not under:
        r += a*ambient[0]
        g += a*ambient[1]
        b += a*ambient[2]
    inv = 1/np.sqrt(dx*dx+dy*dy+dz*dz)
    dot = 2*(dx*nx + dy*ny + dz*nz)
    rx, ry, rz = (dx-dot*nx)*inv, (dy-dot*ny)*inv, (dz-dot*nz)*inv
    for light in lamps:
        if under and not light[7]:
            continue
        u, v, w = light[0]-x, light[1]-y, light[2]-z
        d2 = u*u + v*v + w*w + light[6]
        inv = 1/np.sqrt(d2)
        diffuse = max((nx*u + ny*v + nz*w)*inv, .03)
        spec = max(0., (rx*u + ry*v + rz*w)*inv)**24 if shine > 0 else 0.
        amount = (a * diffuse / np.pi + shine * spec) / d2
        r += light[3]*amount
        g += light[4]*amount
        b += light[5]*amount
    return r, g, b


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
                vz = -dz if wet[j,i] else dz
                hdr[j,i,0], hdr[j,i,1], hdr[j,i,2] = surface(nodes[k], x, y, z, nx, ny, nz, dx, dy, vz, lamps, ambient)
                if wet[j,i] and abs(ox + water*dx) < 92:
                    # The rippling surface picks up the gold directly under each outlet.
                    across = oy + water*dy
                    if abs(across) < 35:
                        for light in lamps:
                            if light[7]:
                                dist = (light[0]-ox-water*dx)**2 + 6*(light[1]-across)**2 + light[6]
                                for c in range(3):
                                    hdr[j,i,c] += .003*light[c+3]/dist
    return hdr, depth, sky, wet


def traced(cam, size, lights, look, ncurtains=0):
    basis = np.stack([cam.right, cam.up, cam.forward])
    lamps = np.array([[*li.pos, *(li.rgb * look["lightGain"]), li.size**2, i < ncurtains] for i, li in enumerate(lights)]).reshape(-1, 8)
    view = world.View(*trace(bridge(), cam.pos, basis, cam.focal(size[1]), *size, lamps, np.array(look["ambient"])))
    # Filter the single-sample bridge before the shutter sweep. Keep depth and sparks sharp.
    view.hdr = cv2.GaussianBlur(view.hdr, (3, 3), .55)
    return view
