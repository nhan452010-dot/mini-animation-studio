"""The planks, piles and rushes stay put across the cut."""

import numpy as np

from kits.world import people
from functools import lru_cache

import numba as nb

from kits import world

CHILD, MAN = (-0.24, 0.03, 0.40), (0.21, 0, 0.40)


def landing():
    from realkit import geo

    rng = np.random.default_rng(81)
    g = geo.Geo()
    for y in np.arange(-7.5, 0.6, 0.2):
        g.add(*geo.box(rng.uniform(1.28, 1.32), rng.uniform(0.183, 0.195), 0.055, (0.1, y, 0.372), 0.005), mat=rng.integers(2))
    for x in (-0.48, 0.68):
        g.add(*geo.box(0.08, 8.15, 0.10, (x, -3.45, 0.294), 0.005))
        for y in (-6.5, -4.5, -2.5, 0.55):
            top = 0.55 if y > 0 else 0.345
            g.add(*geo.tube([[x, y, 0], [x, y, top - 0.01], [x, y, top]], [0.061, 0.056, 0.052], n=14))
            if y > 0:
                for k in range(4):
                    a = np.linspace(0, 2 * np.pi, 32)
                    g.add(
                        *geo.tube(np.stack([x + 0.056 * np.cos(a), y + 0.056 * np.sin(a), 0.44 + 0.011 * k + 0.003 * np.sin(a)], 1), 0.006),
                        mat=1,
                    )

    # Each clump has its own lean. Split leaves fall away from the stiff central stem.
    for _ in range(56):
        root = np.array([rng.uniform(-4.6, -2.22), rng.uniform(-2.5, 2.15), 0])
        for j in range(4):
            p = root + [rng.normal(0, 0.09), rng.normal(0, 0.08), 0]
            h = rng.uniform(0.58, 1.93)
            u = np.linspace(0, 1, 10)
            stem = p + np.stack([rng.uniform(-0.32, 0.23) * u**2, 0.13 * u, h * u], 1)
            g.add(*geo.tube(stem, 0.007 - 0.005 * u, n=5), mat=2)
            if j == 1:
                g.add(*geo.tube(stem[-2:] + (stem[-1] - stem[-2]) * 0.25, 0.016, n=7), mat=3)
            for sign in (-1, 1):
                leaf = p + np.stack([sign * rng.uniform(0.08, 0.36) * u**2, 0.18 * u**2, h * (u - 0.53 * u**4)], 1)
                g.add(*geo.tube(leaf, np.stack([0.002 * (1 - u * 0.9), 0.013 * (1 - u**3) + 0.0003], 1), n=4), mat=2)
    v, tri, quad, tm, qm, _ = g.arrays()
    return v, np.vstack([tri, quad[:, :3], quad[:, [0, 2, 3]]]), np.concatenate([tm, qm, qm])


def mesh_data(mesh):
    mesh.calc_loop_triangles()
    v = np.empty((len(mesh.vertices), 3), "f")
    tri = np.empty((len(mesh.loop_triangles), 3), "i")
    mesh.vertices.foreach_get("co", v.ravel())
    mesh.loop_triangles.foreach_get("vertices", tri.ravel())
    return v, tri


@lru_cache(1)
def place():
    cast = []
    for mesh, spot in zip(people.figures(["child", "watch3"]), (CHILD, MAN)):
        v, tri = mesh_data(mesh)
        mat = np.empty(len(tri), "i")
        mesh.polygons.foreach_get("material_index", mat)
        cast.append((v + spot, tri, mat + 4))
    return landing(), cast


@nb.njit(cache=True)
def trace(x, y, depth, vertices, triangles, material, lamps, albedo, samples, near, shade, colours):
    """Bin primary rays by projected triangle. Interpolate reciprocal depth at the twelve subpixel hits.
    The backlit layer needs direct light only, no secondary paths or screen-space denoiser."""
    h, w, n = near.shape
    for i in range(len(triangles)):
        a, b, c = triangles[i]
        if max(depth[a], depth[b], depth[c]) < 0.01:
            continue
        left = max(0, int(np.floor(min(x[a], x[b], x[c]))))
        right = min(w, int(np.ceil(max(x[a], x[b], x[c]))))
        top = max(0, int(np.floor(min(y[a], y[b], y[c]))))
        bottom = min(h, int(np.ceil(max(y[a], y[b], y[c]))))
        if left >= right or top >= bottom:
            continue
        bx, by = x[b] - x[a], y[b] - y[a]
        cx, cy = x[c] - x[a], y[c] - y[a]
        det = bx * cy - by * cx
        if abs(det) < 1e-10:
            continue
        normal = np.cross(vertices[b] - vertices[a], vertices[c] - vertices[a])
        length = max(1e-12, np.sqrt(normal @ normal))
        k = material[i]
        for light in lamps:
            dx, dy, dz = light[:3] - vertices[a]
            r = max(1e-6, dx * dx + dy * dy + dz * dz + light[6] ** 2)
            cosine = max(0.0, dx * normal[0] + dy * normal[1] + dz * normal[2]) / (length * np.sqrt(r))
            for j in range(3):
                colours[i, j] += light[3 + j] * albedo[k, j] * cosine / (np.pi * r)
        for py in range(top, bottom):
            for px in range(left, right):
                for j in range(n):
                    u, v = px + samples[j, 0] - x[a], py + samples[j, 1] - y[a]
                    q, s = (u * cy - v * cx) / det, (v * bx - u * by) / det
                    if q < 0 or s < 0 or q + s > 1:
                        continue
                    inv = (1 - q - s) / max(0.005, depth[a]) + q / max(0.005, depth[b]) + s / max(0.005, depth[c])
                    if inv > near[py, px, j]:
                        near[py, px, j] = inv
                        shade[py, px, j] = i


@nb.njit(cache=True)
def resolve(near, shade, colours, hdr, z, sky):
    h, w, n = near.shape
    for y in range(h):
        for x in range(w):
            hits, total = 0, 0.0
            for k in range(n):
                if near[y, x, k] > 0:
                    hits += 1
                    total += 1 / near[y, x, k]
                    for j in range(3):
                        hdr[y, x, j] += colours[shade[y, x, k], j] / n
            if hits:
                sky[y, x] = 1 - hits / n
                z[y, x] = total / hits


def clip(cam, v, tri, mat):
    """Cut the long timbers at the near plane before projection as the camera passes above them."""
    depth = (v - cam.pos) @ cam.forward
    inside = depth[tri] >= 0.01
    keep = inside.all(axis=1)
    points, faces, materials = [], [], []
    for i in np.flatnonzero(~keep & inside.any(axis=1)):
        poly = []
        a = tri[i, -1]
        for b in tri[i]:
            if (depth[a] >= 0.01) != (depth[b] >= 0.01):
                poly.append(len(v) + len(points))
                points.append(v[a] + (v[b] - v[a]) * ((0.01 - depth[a]) / (depth[b] - depth[a])))
            if depth[b] >= 0.01:
                poly.append(b)
            a = b
        for j in range(2, len(poly)):
            faces.append([poly[0], poly[j - 1], poly[j]])
            materials.append(mat[i])
    if points:
        return np.vstack([v, points]), np.vstack([tri[keep], faces]), np.concatenate([mat[keep], materials])
    return v, tri[keep], mat[keep]


def layer(cam, size, lights, look, actors=None):
    bank, still = place()
    objects = [bank, *(still if actors is None else actors)]
    v = np.concatenate([o[0] for o in objects])
    offsets = np.cumsum([0] + [len(o[0]) for o in objects])
    tri = np.vstack([o[1] + offsets[i] for i, o in enumerate(objects)])
    mat = np.concatenate([o[2] for o in objects])
    v, tri, mat = clip(cam, v, tri, mat)
    albedo = np.array(
        [
            [0.085, 0.054, 0.032],
            [0.16, 0.098, 0.048],
            [0.038, 0.054, 0.024],
            [0.10, 0.055, 0.033],
            [0.17, 0.106, 0.075],
            [0.03, 0.028, 0.03],
            [0.01, 0.008, 0.007],
        ]
    )
    lamps = [[*li.pos, *li.rgb, li.size] for li in lights]
    if "key" in look:
        key = look["key"]
        lamps.append([*(np.array(key["dir"]) * 1000), *(np.array(key["rgb"]) * 1e6), 0])
    w, h = size
    samples = np.column_stack(((np.arange(12) + 0.5) / 12, ((np.arange(12) * 5) % 12 + 0.5) / 12))
    near = np.zeros((h, w, 12), "f")
    shade = np.empty(near.shape, "i")
    colours = albedo[mat] * look["ambient"]
    trace(*cam.project(v, size), v, tri, mat, np.array(lamps).reshape(-1, 7), albedo, samples, near, shade, colours)
    view = world.View(np.zeros((h, w, 3), "f"), np.full((h, w), np.inf, "f"), np.ones((h, w), "f"), np.zeros((h, w), "f"))
    resolve(near, shade, colours, view.hdr, view.z, view.sky)
    return view
