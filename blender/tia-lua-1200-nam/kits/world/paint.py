"""Pixel work of the world kit: night sky, waves on a mirror, smoke."""
import numba as nb
import numpy as np

from film.camera import NEAR, Camera


def _stars(d, per: float) -> np.ndarray:
    """At most one small star in each cell of the sky."""
    b = np.arcsin(np.clip(d[..., 2], -1, 1)) * per
    row = np.floor(b)
    a = np.arctan2(d[..., 1], d[..., 0]) * per * np.cos((row + 0.5) / per)
    col = np.floor(a)
    h = lambda k: np.modf(np.abs(np.sin(col * 127.1 + row * 311.7 + k * 74.7) * 43758.5453))[0]
    r2 = (a - col - 0.2 - 0.6 * h(1)) ** 2 + (b - row - 0.2 - 0.6 * h(2)) ** 2
    return 2.2 * h(3) ** 14 * np.exp(-r2 / 0.004)


def cover(d: np.ndarray, look: dict) -> np.ndarray:
    """The sky of a shot for view directions d (h, w, 3): one colour at the horizon, another overhead, stars, a moon."""
    low, high = (np.array(look.get(k, v), np.float32) for k, v in (("horizon", (0.010, 0.012, 0.020)), ("zenith", (0.0015, 0.002, 0.005))))
    e = np.clip(d[..., 2:3], 0, 1) ** 0.55
    sky = low * (1 - e) + high * e
    if look.get("stars"):
        sky = sky + (_stars(d, 70.0) + 0.5 * _stars(d[..., [1, 0, 2]], 160.0))[..., None] * look["stars"] * np.clip(d[..., 2:3] * 4, 0, 1)
    if "moon" in look:
        m = look["moon"]
        v = np.array(m["dir"], float)
        a = np.degrees(np.arccos(np.clip(d @ (v / np.linalg.norm(v)), -1, 1)))
        sky = sky + (np.clip((m["degrees"] - a) / (0.12 * m["degrees"]) + 0.5, 0, 1) * m.get("bright", 0.9))[..., None] * np.array([1.0, 0.95, 0.85])
        sky = sky + (0.05 * m.get("bright", 0.9) * np.exp(-a / (3 * m["degrees"])))[..., None] * np.array([0.8, 0.85, 1.0])
    return sky.astype(np.float32)


@nb.njit(cache=True, fastmath=True, parallel=False)
def _ripple(img, out, fres, pos, right, up, fwd, f, waves, t, rough, taps):
    h, w = img.shape[:2]
    for y in range(h):
        vy = (h / 2 - y - 0.5) / f
        for x in range(w):
            vx = (x + 0.5 - w / 2) / f
            dx, dy, dz = fwd[0] + right[0] * vx + up[0] * vy, fwd[1] + right[1] * vx + up[1] * vy, fwd[2] + right[2] * vx + up[2] * vy
            n = np.sqrt(dx * dx + dy * dy + dz * dz)
            dx, dy, dz = dx / n, dy / n, dz / n
            if dz > -1e-5:
                continue
            s = -pos[2] / dz
            px, py = pos[0] + dx * s, pos[1] + dy * s
            foot = s / f                                              # size of the pixel on the water, across; along the view it is 1 / -dz longer
            sx = sy = 0.0
            lost = 0.0
            for k in range(len(waves)):
                kx, ky, amp, om, ph = waves[k]
                kn = np.sqrt(kx * kx + ky * ky)
                keep = np.exp(-0.5 * (kn * foot / max(-dz, 0.05) * 0.5) ** 2)
                c = np.cos(kx * px + ky * py - om * t + ph) * amp * kn
                sx += c * kx / kn * keep
                sy += c * ky / kn * keep
                lost += 0.25 * (amp * kn) ** 2 * (1 - keep)           # waves finer than the pixel only spread the mirror picture
            spread = np.sqrt(lost) + rough
            cr = cg = cb = fr = 0.0
            seed = ((x * 73856093) ^ (y * 19349663)) & 0xFFFF
            jitter = seed / 65536.0
            for k in range(taps):
                u = ((k + jitter) / taps - 0.5) * 2.0
                a, b = sx + spread * 1.3 * np.sin(2.4 * k + 6.28 * jitter) * 0.6, sy + spread * 1.9 * u
                m = 1.0 / np.sqrt(1 + a * a + b * b)
                dn = (-a * dx - b * dy + dz) * m
                rx, ry, rz = dx + 2 * dn * a * m, dy + 2 * dn * b * m, dz - 2 * dn * m
                rz = -abs(rz)                                         # the pixel whose flat mirror looks the same way
                q = rx * fwd[0] + ry * fwd[1] + rz * fwd[2]
                if q < 1e-4:
                    continue
                gx = min(max(w / 2 + f * (rx * right[0] + ry * right[1] + rz * right[2]) / q - 0.5, 0.0), w - 1.001)
                gy = min(max(h / 2 - f * (rx * up[0] + ry * up[1] + rz * up[2]) / q - 0.5, 0.0), h - 1.001)
                i, j = int(gx), int(gy)
                p, r = gx - i, gy - j
                co = min(1.0, max(0.02, -dn))
                fk = 0.02 + 0.98 * (1 - co) ** 5
                w00, w10, w01, w11 = (1 - p) * (1 - r) * fk, p * (1 - r) * fk, (1 - p) * r * fk, p * r * fk
                cr += img[j, i, 0] * w00 + img[j, i + 1, 0] * w10 + img[j + 1, i, 0] * w01 + img[j + 1, i + 1, 0] * w11
                cg += img[j, i, 1] * w00 + img[j, i + 1, 1] * w10 + img[j + 1, i, 1] * w01 + img[j + 1, i + 1, 1] * w11
                cb += img[j, i, 2] * w00 + img[j, i + 1, 2] * w10 + img[j + 1, i, 2] * w01 + img[j + 1, i + 1, 2] * w11
                fr += 1.0
            if fr > 0:
                out[y, x, 0], out[y, x, 1], out[y, x, 2] = cr / fr, cg / fr, cb / fr
                fres[y, x] = 1.0


def _waves(calm: float) -> np.ndarray:
    """Wave numbers, height, speed and phase of 48 small waves; calm 0: a breeze, 1: hardly any."""
    k = np.arange(48)
    length = 0.25 * (28 / 0.25) ** (k / 47)
    a = 0.9 + 1.1 * np.sin(k * 12.9898) * np.abs(np.sin(k * 4.1))
    kn = 2 * np.pi / length
    steep = 0.020 * (1.15 - calm) * (length / 2.0) ** -0.12
    return np.stack([kn * np.sin(a), kn * np.cos(a), steep / kn, np.sqrt(9.81 * kn), 6.2832 * np.modf(np.abs(np.sin(k * 78.233) * 43758.5453))[0]], -1)


def ripple(img: np.ndarray, cam: Camera, size, t: float, calm: float, taps: int = 12):
    """What waves make of the picture in a perfect mirror. -> hdr (with Fresnel), and where the surface was hit."""
    out, hit = np.zeros_like(img), np.zeros(img.shape[:2], np.float32)
    _ripple(img.astype(np.float32), out, hit, cam.pos, cam.right, cam.up, cam.forward, cam.focal(size[1]), _waves(calm), float(t), 0.004, taps)
    return out, hit


@nb.njit(cache=True, fastmath=True)
def _puff(img, zbuf, sx, sy, sr, z, rgb, density):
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


def smoke_over(hdr: np.ndarray, z: np.ndarray, cam: Camera, puffs, lights, look: dict) -> None:
    """Soft balls of smoke, lit by the bursts, over the picture."""
    h, w = z.shape
    x, y, d = cam.project(puffs.pos, (w, h))
    ok = (d > np.maximum(puffs.r * 0.3, NEAR)) & (puffs.density > 1e-3)
    lit = np.zeros((len(d), 3)) + np.array(look.get("ambient", (0.010, 0.012, 0.020)), float) * 1.4
    for li in lights:
        e = ((puffs.pos - li.pos) ** 2).sum(1) + li.size ** 2 + puffs.r ** 2
        lit += np.asarray(li.rgb) * float(look.get("lightGain", 1.0)) / e[:, None] * 0.045 * float(look.get("smokeGain", 0.12))
    order = np.flatnonzero(ok)[np.argsort(-d[ok])]
    _puff(hdr, z, x[order], y[order], np.minimum(puffs.r[order] * cam.focal(h) / d[order], 3 * h), d[order].astype(np.float32), lit[order], puffs.density[order])
