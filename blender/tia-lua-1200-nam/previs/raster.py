"""A small software renderer: triangles with depth, plain surfaces lit by the fireworks, haze, water that mirrors, soft smoke."""
import numba as nb
import numpy as np

from film.camera import NEAR, Camera
from film.types import Light, Puffs

from .shapes import Mesh


@nb.njit(cache=True, fastmath=True)
def _fill(tri, ids, f, zbuf, idbuf):
    """tri (n, 3, 3): right, up, depth in camera space. Nearer than NEAR is cut away."""
    h, w = zbuf.shape
    near = NEAR
    poly, cut = np.zeros((4, 3)), np.zeros((3, 3))
    for i in range(len(tri)):
        n = 0
        for k in range(3):
            p, q = tri[i, k], tri[i, (k + 1) % 3]
            if p[2] > near:
                poly[n] = p
                n += 1
            if (p[2] > near) != (q[2] > near):
                u = (near - p[2]) / (q[2] - p[2])
                for c in range(3):
                    poly[n, c] = p[c] + (q[c] - p[c]) * u
                n += 1
            if n == 4:
                break
        for j in range(n - 2):
            cut[0], cut[1], cut[2] = poly[0], poly[j + 1], poly[j + 2]
            iz0, iz1, iz2 = 1 / cut[0, 2], 1 / cut[1, 2], 1 / cut[2, 2]
            x0, y0 = w / 2 + f * cut[0, 0] * iz0, h / 2 - f * cut[0, 1] * iz0
            x1, y1 = w / 2 + f * cut[1, 0] * iz1, h / 2 - f * cut[1, 1] * iz1
            x2, y2 = w / 2 + f * cut[2, 0] * iz2, h / 2 - f * cut[2, 1] * iz2
            area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(area) < 1e-12:
                continue
            ylo, yhi = max(int(np.floor(min(y0, y1, y2) - 0.5)), 0), min(int(np.ceil(max(y0, y1, y2) + 0.5)), h)
            xlo, xhi = max(int(np.floor(min(x0, x1, x2) - 0.5)), 0), min(int(np.ceil(max(x0, x1, x2) + 0.5)), w)
            inv = 1 / area
            for y in range(ylo, yhi):
                py = y + 0.5
                for x in range(xlo, xhi):
                    px = x + 0.5
                    a = ((x1 - px) * (y2 - py) - (x2 - px) * (y1 - py)) * inv
                    b = ((x2 - px) * (y0 - py) - (x0 - px) * (y2 - py)) * inv
                    c = 1 - a - b
                    if a < -1e-9 or b < -1e-9 or c < -1e-9:
                        continue
                    z = 1 / (a * iz0 + b * iz1 + c * iz2)
                    if z < zbuf[y, x]:
                        zbuf[y, x] = z
                        idbuf[y, x] = ids[i]


@nb.njit(cache=True, fastmath=True)
def _shade(zbuf, idbuf, normal, albedo, glow, pos, right, up, fwd, f, lp, lc, ls, ambient, key, keydir, haze, reach, out):
    h, w = zbuf.shape
    for y in range(h):
        vy = (h / 2 - y - 0.5) / f
        for x in range(w):
            i = idbuf[y, x]
            if i < 0:
                continue
            z = zbuf[y, x]
            vx = (x + 0.5 - w / 2) / f
            dx, dy, dz = fwd[0] + right[0] * vx + up[0] * vy, fwd[1] + right[1] * vx + up[1] * vy, fwd[2] + right[2] * vx + up[2] * vy
            wx, wy, wz = pos[0] + dx * z, pos[1] + dy * z, pos[2] + dz * z
            nx, ny, nz = normal[i, 0], normal[i, 1], normal[i, 2]
            if nx * dx + ny * dy + nz * dz > 0:
                nx, ny, nz = -nx, -ny, -nz
            sky = 0.55 + 0.45 * nz
            k = max(0.0, nx * keydir[0] + ny * keydir[1] + nz * keydir[2])
            r, g, b = ambient[0] * sky + key[0] * k, ambient[1] * sky + key[1] * k, ambient[2] * sky + key[2] * k
            for j in range(len(ls)):
                lx, ly, lz = lp[j, 0] - wx, lp[j, 1] - wy, lp[j, 2] - wz
                d2 = lx * lx + ly * ly + lz * lz
                d = np.sqrt(d2) + 1e-9
                c = (nx * lx + ny * ly + nz * lz) / d
                wrap = min(1.0, ls[j] / d) * 0.5                      # a wide source also reaches surfaces that lean away
                c = max(0.0, (c + wrap) / (1 + wrap)) * 0.3183 / (d2 + ls[j] * ls[j])
                r += lc[j, 0] * c
                g += lc[j, 1] * c
                b += lc[j, 2] * c
            r, g, b = r * albedo[i, 0] + glow[i, 0], g * albedo[i, 1] + glow[i, 1], b * albedo[i, 2] + glow[i, 2]
            m = np.exp(-z / reach)
            out[y, x, 0] = r * m + haze[0] * (1 - m)
            out[y, x, 1] = g * m + haze[1] * (1 - m)
            out[y, x, 2] = b * m + haze[2] * (1 - m)


@nb.njit(cache=True, fastmath=True)
def _smoke(img, zbuf, sx, sy, sr, z, rgb, density):
    h, w = zbuf.shape
    for i in range(len(sx)):
        r = sr[i]
        for y in range(max(int(sy[i] - r), 0), min(int(sy[i] + r) + 1, h)):
            for x in range(max(int(sx[i] - r), 0), min(int(sx[i] + r) + 1, w)):
                u = ((x + 0.5 - sx[i]) ** 2 + (y + 0.5 - sy[i]) ** 2) / (r * r)
                if u >= 1 or zbuf[y, x] < z[i]:
                    continue
                a = 1 - np.exp(-density[i] * (1 - u) ** 2)
                for c in range(3):
                    img[y, x, c] = img[y, x, c] * (1 - a) + rgb[i, c] * a


def stars(d, per: float = 70.0) -> np.ndarray:
    """Brightness of a star field for view directions d (..., 3): few bright stars, many faint ones, and the pale band of the Milky Way."""
    band = np.exp(-((d @ np.array([.50, .28, .82])) / .20) ** 2)
    cloud = .5 + .25 * np.sin(d @ np.array([9.0, 4, 7]) + 2 * np.sin(d @ np.array([3.0, 11, 5]))) + .25 * np.sin(d @ np.array([21.0, 17, 13]) + 2 * np.sin(d @ np.array([15.0, 8, 27])))
    return _layer(d, per, .0075) + (.16 + .34 * band) * _layer(d[..., [1, 0, 2]], 2.3 * per, .02) + .020 * band * cloud ** 2


def _layer(d, per: float, wide: float) -> np.ndarray:
    """At most one star in each cell of the sky."""
    b = np.arcsin(np.clip(d[..., 2], -1, 1)) * per
    row = np.floor(b)
    a = np.arctan2(d[..., 1], d[..., 0]) * per * np.cos((row + 0.5) / per)
    col = np.floor(a)

    def h(k):
        return np.modf(np.abs(np.sin(col * 127.1 + row * 311.7 + k * 74.7) * 43758.5453))[0]
    r2 = (a - col - 0.2 - 0.6 * h(1)) ** 2 + (b - row - 0.2 - 0.6 * h(2)) ** 2
    return 2.2 * h(3) ** 14 * np.exp(-r2 / wide)


def background(cam: Camera, size, look: dict) -> np.ndarray:
    """Night or dusk sky: a colour at the horizon that turns into another overhead, stars, a moon."""
    w, h = size
    f = cam.focal(h)
    vx, vy = np.meshgrid((np.arange(w) + 0.5 - w / 2) / f, (h / 2 - np.arange(h) - 0.5) / f)
    d = cam.forward + vx[..., None] * cam.right + vy[..., None] * cam.up
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    low, high = (np.array(look.get(k, v), float) for k, v in (("horizon", (0.010, 0.012, 0.020)), ("zenith", (0.0015, 0.002, 0.005))))
    e = np.clip(d[..., 2:3], 0, 1) ** 0.55
    sky = low * (1 - e) + high * e
    if look.get("stars"):
        sky += stars(d)[..., None] * look["stars"] * np.clip(d[..., 2:3] * 4, 0, 1)
    if "moon" in look:
        m = look["moon"]
        v = np.array(m["dir"], float)
        a = np.degrees(np.arccos(np.clip(d @ (v / np.linalg.norm(v)), -1, 1)))
        sky += (np.clip((m["degrees"] - a) / (0.12 * m["degrees"]) + 0.5, 0, 1) * m.get("bright", 0.9))[..., None] * np.array([1.0, 0.95, 0.85])
        sky += (0.05 * m.get("bright", 0.9) * np.exp(-a / (3 * m["degrees"])))[..., None] * np.array([0.8, 0.85, 1.0])
    return sky.astype(np.float32)


def render(cam: Camera, size, mesh: Mesh, lights: list[Light], smoke: Puffs | None, look: dict, sky: np.ndarray | None = None):
    """-> hdr (h, w, 3), z (h, w), mask of water. Lights are multiplied by look["lightGain"]."""
    w, h = size
    z, ids = np.full((h, w), np.inf, np.float32), np.full((h, w), -1, np.int32)
    hdr = (background(cam, size, look) if sky is None else sky).astype(np.float32).copy()
    gain = float(look.get("lightGain", 1.0))
    lp = np.array([li.pos for li in lights], np.float64).reshape(-1, 3)
    lc = np.array([li.rgb for li in lights], np.float64).reshape(-1, 3) * gain
    ls = np.array([li.size for li in lights], np.float64)
    if len(mesh.tri):
        f = cam.focal(h)
        q = cam.view(mesh.tri.reshape(-1, 3)).reshape(-1, 3, 3)
        front = q[:, :, 2].max(1) > NEAR
        reach_x, reach_y = 0.5 * w / f, 0.5 * h / f
        dz = np.maximum(q[..., 2], NEAR)
        inside = ~((q[..., 0] > reach_x * dz).all(1) | (q[..., 0] < -reach_x * dz).all(1) | (q[..., 1] > reach_y * dz).all(1) | (q[..., 1] < -reach_y * dz).all(1))
        keep = np.flatnonzero(front & inside)
        _fill(q[keep], keep.astype(np.int32), f, z, ids)
        key = look.get("key", {})
        kd = np.array(key.get("dir", (0.3, -0.5, 0.8)), float)
        haze = look.get("haze", (0.006, 0.008, 0.014, 4000.0))
        _shade(z, ids, mesh.normal, mesh.albedo, mesh.glow, cam.pos, cam.right, cam.up, cam.forward, f, lp, lc, ls,
               np.array(look.get("ambient", (0.010, 0.012, 0.020)), float), np.array(key.get("rgb", (0, 0, 0)), float), kd / np.linalg.norm(kd),
               np.array(haze[:3], float), float(haze[3]), hdr)
    water = np.zeros((h, w), bool)
    if len(mesh.tri) and mesh.water.any():
        water = (ids >= 0) & mesh.water[np.maximum(ids, 0)]
    if smoke is not None and len(smoke.r):
        f = cam.focal(h)
        x, y, d = cam.project(smoke.pos, size)
        ok = (d > np.maximum(smoke.r * 0.3, NEAR)) & (smoke.density > 1e-3)
        lit = np.zeros((len(d), 3)) + np.array(look.get("ambient", (0.010, 0.012, 0.020)), float) * 1.4
        for p, c, s in zip(lp, lc, ls):
            e = ((smoke.pos - p) ** 2).sum(1) + s * s + smoke.r ** 2
            lit += c / e[:, None] * 0.045 * float(look.get("smokeGain", 0.12))
        order = np.flatnonzero(ok)[np.argsort(-d[ok])]
        _smoke(hdr, z, x[order], y[order], np.minimum(smoke.r[order] * f / d[order], 3 * h), d[order].astype(np.float32), lit[order], smoke.density[order])
    return hdr, z, water


def mirror(cam: Camera) -> Camera:
    """The camera under the water that sees what the surface z = 0 reflects. Its picture is upside down on purpose."""
    s = np.array([1.0, 1.0, -1.0])
    return Camera(cam.pos * s, cam.right * s, cam.up * s, cam.forward * s, cam.vfov)
