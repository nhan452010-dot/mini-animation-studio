"""Moving opaque layer. Sample the same trajectories through the open shutter."""

from functools import lru_cache

import numba as nb
import numpy as np

from film import Puffs, Segments
from kits.world import people
from shots.s03.s03_workshop import pitch


@nb.njit(cache=True)
def triangles(x, y, d, faces, colour, hdr, z):
    h, w = z.shape
    for k, (i, j, l) in enumerate(faces):
        if min(d[i], d[j], d[l]) < 0.05:
            continue
        x0, x1 = max(0, int(np.ceil(min(x[i], x[j], x[l])))), min(w - 1, int(max(x[i], x[j], x[l])))
        y0, y1 = max(0, int(np.ceil(min(y[i], y[j], y[l])))), min(h - 1, int(max(y[i], y[j], y[l])))
        if x1 < x0 or y1 < y0:
            continue
        ax, ay, bx, by = x[j] - x[i], y[j] - y[i], x[l] - x[i], y[l] - y[i]
        det = ax * by - ay * bx
        if abs(det) < 1.0e-7:
            continue
        for v in range(y0, y1 + 1):
            for u in range(x0, x1 + 1):
                a = ((u - x[i]) * by - (v - y[i]) * bx) / det
                b = ((v - y[i]) * ax - (u - x[i]) * ay) / det
                if min(a, b, 1 - a - b) < 0:
                    continue
                depth = 1.0 / ((1 - a - b) / d[i] + a / d[j] + b / d[l])
                if depth < z[v, u]:
                    z[v, u] = depth
                    for c in range(3):
                        hdr[v, u, c] = colour[k % len(colour), c]


@lru_cache(maxsize=1)
def cast():
    recipes = [dict(people.RECIPES["runner"], at=i / 16, arms=arm) for arm in ("up", "shield") for i in range(8)]
    result = []
    for mesh in people.figures(recipes):
        v = np.empty(len(mesh.vertices) * 3, np.float32)
        mesh.vertices.foreach_get("co", v)
        f = np.empty(len(mesh.polygons) * 3, np.int32)
        mesh.polygons.foreach_get("vertices", f)
        result.append((v.reshape(-1, 3), f.reshape(-1, 3)))
    return result


def runner(age, side):
    # Enter the doorway from the lit room. Bend forward to recover from a missed step.
    dist = age * 4.95
    x = side * (0.225 + 0.23 * max(dist, 0)) + 0.065 * max(dist, 0)
    return np.array([x, -2.22 - dist, 0.0])


def people_at(t, s, cam, size, hdr, z):
    if not s["events"][2]["t"] - 0.33 < t < s["events"][3]["t"] + 2.2:
        return
    for index, side in enumerate((-1, 1)):
        age = t - s["events"][2 + index]["t"] + 0.05
        if not -0.27 < age < 2.2:
            continue
        v, f = cast()[index * 8 + int((age + 1) * 15) % 8]
        lean = 0.19 + 0.22 * np.exp(-(((age - 0.24) / 0.11) ** 2))
        a = side * 0.33 + 0.09 * np.sin(14 * age)
        ca, sa = np.cos(a), np.sin(a)
        body = v @ np.array([[-ca, -sa, 0], [sa, -ca, 0], [lean * sa, -lean * ca, 1 - lean**2 / 2]])
        body[:, 1] += lean * 0.46
        body[:, 2] += 0.065 * abs(np.sin(12 * age))
        pos = runner(age, side)
        pos[0] += side * np.clip(-age - 0.15, 0, 0.17) * 5
        body = body * (1 - 0.075 * index) + pos
        # Fire behind: only what turns away from us towards the door or the roof catches light.
        normal = np.cross(body[f[:, 1]] - body[f[:, 0]], body[f[:, 2]] - body[f[:, 0]])
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
        centre = body[f].mean(1)
        eye = cam.pos - centre
        normal *= np.sign((normal * eye).sum(1, keepdims=True))                       # the side we see
        glow = np.zeros(len(f))
        for lamp, power in (((0, -2.3, 1.4), 9.0), ((0, -1.0, 4.6), 14.0)):
            way = np.asarray(lamp) - centre
            d2 = (way**2).sum(1)
            glow += power * np.maximum(0, (normal * way).sum(1) / np.sqrt(d2) + .05) / (d2 + 1)
        # Close to the lens they cross many pixels while the shutter is open: a lit edge would print stripes, so they turn black.
        away = np.clip((np.linalg.norm(cam.pos - pos) - 4.2) / 2.6, 0, 1)
        colour = away * glow[:, None] * np.array([0.75, 0.20, 0.035]) + [0.0017, 0.0011, 0.0014]
        triangles(*cam.project(body, size), f, colour, hdr, z)


def sleeve(t, s):
    age = t - s["events"][3]["t"] + 0.05
    lag = np.linspace(0, 0.52, 16)
    p = np.array([runner(age - a, 1) for a in lag]) + [0.36, -0.16, 1.37]
    p[:, 2] += lag * 1.27
    p[:, 0] += lag * (0.49 + 0.15 * np.sin(lag * 19 + age * 8))
    return Puffs(p, 0.07 + 0.31 * lag, np.where((lag < age) & (age - lag < 1.84), 1.05 * (1 - lag / 0.55), 0), np.arange(len(p)) + 6.0)


@lru_cache(maxsize=1)
def pieces():
    rng = np.random.default_rng(320)
    # 22 strips on each slope, seven courses. Lift starts over the left-hand hearth.
    x, y = np.meshgrid(np.linspace(-3.64, 3.64, 22), np.r_[-7:0, 1:8] * 0.33)
    x, y = x.ravel(), y.ravel()
    tile = np.stack([x, y, pitch(x, y) + 0.09], 1)
    timber = tile[rng.choice(len(tile), 30, False)] + [0, 0, 0.14]
    panels = [[x, -2.28, z] for x, z in [(-0.33, 1.27), (0.33, 1.27), (-1.94, 1.53), (1.94, 1.53)]]
    paper = np.column_stack([rng.choice([-1.93, 1.93], 260) + rng.uniform(-0.67, 0.67, 260), np.full(260, -2.32), rng.uniform(1, 2.1, 260)])
    pos = np.vstack([tile, timber, panels, paper])
    n = len(pos)
    scale = np.vstack(
        [
            np.tile([0.33, 0.39, 0.046], (308, 1)),
            rng.uniform([0.72, 0.09, 0.09], [1.83, 0.16, 0.17], (30, 3)),
            [[0.6, 0.085, 2.42]] * 2,
            [[1.32, 0.066, 1.02]] * 2,
            rng.uniform([0.04, 0.005, 0.04], [0.175, 0.009, 0.19], (260, 3)),
        ]
    )
    vel = rng.uniform([-4, -3, 2], [4, 3, 10], (n, 3))
    vel[:338, :2] += pos[:338, :2] * [1.15, 1.88]
    vel[338:] += [0, -9, -2.3]
    vel[338:342, 0] = [-7, 7, -8, 8]
    spin = rng.normal(0, 6, (n, 3))
    # A low kick has less time to clear the eaves. Give those tiles more
    # outward velocity so they never hang in mid-air above the walls.
    for i in range(338):
        axis = int(abs(pos[i, 1]) / 3 > abs(pos[i, 0]) / 4)
        side = np.sign(pos[i, axis])
        edge = (4.45 if axis == 0 else 3.38) + 0.5 * scale[i, 0]
        vel[i, axis] = side * max(side * vel[i, axis], (edge - abs(pos[i, axis])) * 5.1 / vel[i, 2])
    return pos, scale, vel, spin, rng.uniform(0.24, 1, n)


def launch(cam, p, v):
    v = v.copy()
    # The two lintel fragments fan out past the runners, clear of their heads.
    v[333, 0] -= 3.4
    v[337, 0] += 3.1
    for i, side, seconds in [(35, -1, 1.32), (311, 1, 1.58)]:
        target = cam.pos + [side * 0.53, 0.92, 0.16]
        v[i] = (target - p[i]) / seconds + [0, 0, 4.905 * seconds]
    return v


def debris(t, s, cam, size, hdr, z):
    bang, roof = s["pyro"][:2]
    p, scale, v, spin, shade = pieces()
    when = roof["t"] + np.linalg.norm(p[:338, :2] - roof["pos"][:2], axis=1) * 0.039
    age = np.maximum(0, t - np.r_[when, np.full(len(p) - 338, bang["t"] + 0.03)])
    v = launch(cam, p, v)
    # Paper brakes in the air. Heavy debris ricochets once on the court.
    a = age[:, None]
    flight = p + v * a - a * a * [0, 0, 4.905]
    flight[342:] = p[342:] + (v[342:] - [1, 0, -1.9]) * (1 - np.exp(-2.6 * a[342:])) / 2.6 + a[342:] * [1, 0, -1.9]
    impact = (v[:, 2] + np.sqrt(v[:, 2] ** 2 + 19.62 * p[:, 2])) / 9.81
    hit = np.maximum(age - impact, 0)
    flight[:342, :2] -= v[:342, :2] * hit[:342, None] * 0.88
    flight[:342, 2] = np.maximum(flight[:342, 2], 0.062 + np.maximum(0, 2.4 * hit[:342] - 4.905 * hit[:342] ** 2))
    from scipy.spatial.transform import Rotation

    ang = spin * np.minimum(a, impact[:, None] + 0.38)
    ang[:308, 0] -= np.sign(p[:308, 1]) * 0.34
    # Stop the tumble on impact before aligning the fragments with the earth.
    # Shortest-path rotation avoids a full spin back through upright.
    settle = np.clip(hit[:342] / 0.42, 0, 1)
    matrix = Rotation.from_rotvec(ang).as_matrix()
    yaw = np.arctan2(matrix[:342, 1, 0], matrix[:342, 0, 0])
    flat = Rotation.from_euler("Z", yaw[:, None])
    flat[338:342] = flat[338:342] * Rotation.from_euler("X", np.pi / 2)
    current = Rotation.from_matrix(matrix[:342])
    arc = (flat * current.inv()).as_rotvec()
    matrix[:342] = (Rotation.from_rotvec(arc * settle[:, None]) * current).as_matrix()
    # Test the lowest corner, including the long end of a rotating beam.
    low = 0.5 * (np.abs(matrix[:, 2, :]) * scale).sum(1)
    inside = (abs(flight[:338, 0]) < 4.2) & (abs(flight[:338, 1]) < 3.15)
    flight[:338, 2] = np.maximum(flight[:338, 2], inside * (3.12 + low[:338]))
    flight[:342, 2] = np.maximum(flight[:342, 2] - 0.06 * settle, low[:342] + 0.002)
    cube = np.array([[i, j, k] for k in (-0.5, 0.5) for j in (-0.5, 0.5) for i in (-0.5, 0.5)])
    local = cube * scale[:, None]
    # Taper the tail of each clay tile and break one corner on impact.
    local[:308, [2, 3, 6, 7], 0] *= 0.74
    local[:308, [0, 4], 1] *= shade[:308, None]
    local[342:, [1, 3], 2] *= 0.43
    corners = local @ matrix.transpose(0, 2, 1) + flight[:, None]
    q = np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])
    face = q[:, [[0, 1, 2], [0, 2, 3]]].reshape(-1, 3)
    f = face[None] + 8 * np.arange(len(p))[:, None, None]
    delta = np.array([-0.45, -0.9, 4.3]) - flight
    lambert = np.einsum("ij,ijk->ik", delta, matrix)
    dot = np.column_stack([-lambert[:, 2], lambert[:, 2], -lambert[:, 1], lambert[:, 1], -lambert[:, 0], lambert[:, 0]])
    d2 = 1 + (delta * delta).sum(1)
    lit = np.maximum(0, dot) / np.sqrt(d2[:, None]) * shade[:, None] * 2.3 / d2[:, None]
    lit[308:342] *= 2
    lit[:338] += (shade[:338, None] ** 4) * 0.043 * np.exp(-0.8 * a[:338])
    lit[:308, 2:] += 0.063 * shade[:308, None]
    lit[308:338, 4:] += 0.22 * np.exp(-a[308:338])
    lit[338:342] += 25 * np.exp(-age[338:342, None] * 52)
    lit[342:] += 0.6 * shade[342:, None] * np.exp(-a[342:] * 2.35)
    rgb = lit[:, :, None] * [1, 0.28, 0.041] + [0.002, 0.002, 0.003]
    start = 0 if t >= roof["t"] else 338
    if t >= roof["t"]:
        shadows(corners[:338], flight[:338], cam, size, hdr)
    triangles(*cam.project(corners.reshape(-1, 3), size), f[start:].reshape(-1, 3), rgb[start:].reshape(-1, 3).repeat(2, 0), hdr, z)


def shadows(corners, centres, cam, size, hdr):
    import cv2

    # Penumbra under settling debris, cast away from the doorway.
    flat = corners[(centres[:, 2] < 0.68) & (centres[:, 1] < -2.5) & (centres[:, 1] > cam.pos[1] + 1)].copy()
    if not len(flat):
        return
    flat[:, :, 0] += flat[:, :, 2] * np.sign(flat[:, :, 0]) * 0.24
    flat[:, :, 1] -= flat[:, :, 2] * 0.98
    flat[:, :, 2] = -0.01
    x, y, d = cam.project(flat.reshape(-1, 3), size)
    shade = np.ones(hdr.shape[:2], np.float32)
    for poly in np.stack([x, y], 1).astype(np.int32).reshape(-1, 8, 2):
        cv2.fillConvexPoly(shade, cv2.convexHull(poly), 0.25)
    hdr *= cv2.GaussianBlur(shade, (0, 0), size[1] / 450)[:, :, None]


def trails(t, s, cam):
    if t < s["pyro"][1]["t"]:
        return None
    p, scale, v, spin, shade = pieces()
    v = launch(cam, p, v)
    # Chips shed glowing fragments as the frame comes apart.
    idx = np.repeat(np.r_[0:308:6, 35, 308:338], 39)
    rng = np.random.default_rng(323)
    lag = rng.uniform(0, 0.18, len(idx))
    roof = s["pyro"][1]
    age = t - roof["t"] - np.linalg.norm(p[idx, :2] - roof["pos"][:2], axis=1) * 0.039
    star = lambda a: p[idx] + v[idx] * a[:, None] - a[:, None] ** 2 * [0, 0, 4.905]
    pos = star(age - lag) + rng.normal(0, 0.64, (len(idx), 3)) * lag[:, None]
    on = (age > lag) & (pos[:, 2] > 0.05)
    energy = 0.009 * rng.random(len(idx)) ** 2 * (1 - lag / 0.18) ** 2 * np.exp(-age)
    rgb = energy[:, None] * np.column_stack([np.ones(len(idx)), 0.53 - lag * 2, 0.12 - lag * 0.65])
    speed = v[idx[on]] - age[on, None] * [0, 0, 9.81]
    return Segments(pos[on], pos[on] - speed * 0.003, rgb[on], np.full(on.sum(), 0.003), np.ones(on.sum(), np.uint8))
