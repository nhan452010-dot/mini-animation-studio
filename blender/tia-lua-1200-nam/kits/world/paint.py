"""Pixel work of the world kit: night sky, waves on a mirror, smoke."""
import numba as nb
import numpy as np

from film.camera import NEAR, Camera

from .burn import _rand


@nb.njit(cache=True)
def _stars(d, per: float) -> np.ndarray:
    """Filter each star over the pixel footprint so distant points do not blink during zooms."""
    h, w = d.shape[:2]
    out = np.zeros((h, w), np.float32)
    dx = d[h // 2, min(w - 1, w // 2 + 1)] - d[h // 2, w // 2]
    variance = 0.004 + np.dot(dx, dx) * per ** 2 / 6
    for i in range(h):
        for j in range(w):
            x, y, z = d[i, j]
            if z <= 0:
                continue
            b = np.arcsin(min(z, 1.0)) * per
            row = np.floor(b)
            a = np.arctan2(y, x) * per * np.cos((row + 0.5) / per)
            col = np.floor(a)
            seed = col * 127.1 + row * 311.7
            power = (abs(np.sin(seed + 3 * 74.7) * 43758.5453) % 1) ** 17
            u = a - col - 0.2 - 0.6 * (abs(np.sin(seed + 74.7) * 43758.5453) % 1)
            v = b - row - 0.2 - 0.6 * (abs(np.sin(seed + 2 * 74.7) * 43758.5453) % 1)
            out[i, j] = 2.2 * power * (0.004 / variance) * np.exp(-(u * u + v * v) / variance)
    return out


def cover(d: np.ndarray, look: dict) -> np.ndarray:
    """The sky of a shot for view directions d (h, w, 3): one colour at the horizon, another overhead, stars, a moon."""
    low, high = (np.array(look.get(k, v), np.float32) for k, v in (("horizon", (0.010, 0.012, 0.020)), ("zenith", (0.0015, 0.002, 0.005))))
    e = np.clip(d[..., 2:3], 0, 1) ** 0.55
    sky = low * (1 - e) + high * e
    if look.get("stars"):
        sky = sky + (_stars(d, 70.0) + 0.5 * _stars(d[..., [1, 0, 2]].copy(), 160.0))[..., None] * look["stars"] * np.clip(d[..., 2:3] * 4, 0, 1)
    if "moon" in look:
        m = look["moon"]
        v = np.array(m["dir"], float)
        a = np.degrees(np.arccos(np.clip(d @ (v / np.linalg.norm(v)), -1, 1)))
        sky = sky + (np.clip((m["degrees"] - a) / (0.12 * m["degrees"]) + 0.5, 0, 1) * m.get("bright", 0.9))[..., None] * np.array([1.0, 0.95, 0.85])
        sky = sky + (0.05 * m.get("bright", 0.9) * np.exp(-a / (3 * m["degrees"])))[..., None] * np.array([0.8, 0.85, 1.0])
    return sky.astype(np.float32)


@nb.njit(cache=True, fastmath=True, parallel=False)
def _ripple(img, out, fres, pos, right, up, fwd, f, waves, t, rough, taps, drops, wet):
    h, w = wet.shape
    bottom = img.shape[0] - 1.001
    for y in range(h):
        vy = (h / 2 - y - 0.5) / f
        for x in range(w):
            if wet[y, x] <= 0:
                continue
            vx = (x + 0.5 - w / 2) / f
            dx, dy, dz = fwd[0] + right[0] * vx + up[0] * vy, fwd[1] + right[1] * vx + up[1] * vy, fwd[2] + right[2] * vx + up[2] * vy
            n = np.sqrt(dx * dx + dy * dy + dz * dz)
            dx, dy, dz = dx / n, dy / n, dz / n
            if dz > -1e-5:
                continue
            s = -pos[2] / dz
            px, py = pos[0] + dx * s, pos[1] + dy * s
            foot = s / f
            sx = sy = lost = 0.0
            for k in range(len(waves)):
                kx, ky, amp, om, ph = waves[k]
                along = kx * dx + ky * dy
                # The far end of a pixel covers much more water than its width suggests.
                width2 = (kx * kx + ky * ky + (along / dz) ** 2) * foot ** 2
                keep = np.exp(-width2 / 16)
                if keep > 1e-5:
                    c = np.cos(kx * px + ky * py - om * t + ph) * amp * keep
                    sx += c * kx
                    sy += c * ky
                lost += 0.25 * amp ** 2 * (kx * kx + ky * ky) * (1 - keep ** 2)
            for i in range(len(drops)):
                x0, y0, when, strength = drops[i]
                age = t - when
                if age <= 0:
                    continue
                ax, ay = px - x0, py - y0
                dist = np.sqrt(ax * ax + ay * ay + 1e-10)
                # A travelling train of capillary waves, damped as its circumference grows.
                r = dist - 0.32 * age
                band = 0.026 + 0.025 * age
                phase = 195 * r + 16 * age
                slope = strength * 0.24 * np.sin(phase) * np.exp(-(r / band) ** 2 - age * 1.1 - (60 * foot) ** 2)
                slope *= (1 - np.exp(-age * 40)) / dist
                sx += ax * slope
                sy += ay * slope
            spread = np.sqrt(lost + rough ** 2)
            norm = max(1e-6, np.sqrt(dx * dx + dy * dy))
            east, north = dx / norm, dy / norm
            cr = cg = cb = fr = 0.0
            # Adjacent facets share a crest. Break up the reflection in short bars, not screen-space salt.
            crest = _eddy(x * 0.20 - t * 1.4, y * 0.93 + t * 0.54, 7163)
            glint = _eddy(x * 0.72 + t * 1.8, y * 1.17 + t * 0.91, 4731)
            jitter = 0.5 + 0.34 * crest + 0.16 * glint
            for k in range(taps):
                u = ((k + jitter) / taps - 0.5) * 2.0
                # Scatter along the viewing direction so a light breaks into a vertical path even after a pan.
                lateral = 0.94 * np.sin(2.4 * k + 6.28 * jitter)
                reach = 2.1 * u * (0.7 + 0.6 * u * u)
                a = sx + spread * (east * reach - north * lateral)
                b = sy + spread * (north * reach + east * lateral)
                m = 1.0 / np.sqrt(1 + a * a + b * b)
                dn = (-a * dx - b * dy + dz) * m
                rx, ry, rz = dx + 2 * dn * a * m, dy + 2 * dn * b * m, dz - 2 * dn * m
                rz = -abs(rz)                                         # the pixel whose flat mirror looks the same way
                q = rx * fwd[0] + ry * fwd[1] + rz * fwd[2]
                if q < 1e-4:
                    continue
                gx = min(max(w / 2 + f * (rx * right[0] + ry * right[1] + rz * right[2]) / q + 0.5, 0.0), w + 0.999)
                gy = min(max(h / 2 - f * (rx * up[0] + ry * up[1] + rz * up[2]) / q - 0.5, 0.0), bottom)
                i, j = int(gx), int(gy)
                p, r = gx - i, gy - j
                co = min(1.0, max(0.02, -dn))
                transmitted = np.sqrt(1.333 ** 2 - 1 + co * co)
                rs = (co - transmitted) / (co + transmitted)
                rp = (1.333 ** 2 * co - transmitted) / (1.333 ** 2 * co + transmitted)
                fk = 0.5 * (rs * rs + rp * rp)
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
    length = 0.065 * (45 / 0.065) ** (k / 47)
    a = 0.9 + 1.1 * np.sin(k * 12.9898) * np.abs(np.sin(k * 4.1))
    kn = 2 * np.pi / length
    wind = 1 - np.clip(calm, 0, 1)
    swell = 0.0055 * np.exp(-0.5 * (np.log(length / 11) / 1.2) ** 2)
    steep = (0.025 * wind ** 1.4 + 0.0002) * (length / 2.0) ** -0.09 + swell * (0.12 + wind)
    return np.stack([kn * np.sin(a), kn * np.cos(a), steep / kn, np.sqrt(9.81 * kn), 6.2832 * np.modf(np.abs(np.sin(k * 78.233) * 43758.5453))[0]], -1)


def ripple(img: np.ndarray, cam: Camera, size, t: float, calm: float, taps: int = 16, *, drops=(), wet=None):
    """What waves make of the picture in a perfect mirror. -> hdr (with Fresnel), and where the surface was hit."""
    w, h = size
    mask = np.ones((h, w), np.float32) if wet is None else wet
    out, hit = np.zeros((h, w, 3), np.float32), np.zeros((h, w), np.float32)
    events = np.asarray([[*d["pos"], d["t"], d.get("strength", 1.0)] for d in drops], float).reshape(-1, 4)
    rough = 0.0002 + 0.0038 * (1 - calm)
    # A wave can look outside the mirror. Continue the local background, not a bright star on the last column.
    mirror = np.empty((img.shape[0], w + 2, 3), np.float32)
    mirror[:, 1:-1] = img
    band = min(w, max(9, h // 16))
    mirror[:, 0] = np.median(img[:, :band], axis=1)
    mirror[:, -1] = np.median(img[:, -band:], axis=1)
    _ripple(mirror, out, hit, cam.pos, cam.right, cam.up, cam.forward, cam.focal(h), _waves(calm), float(t), rough, taps, events, mask)
    if calm < 1.0:
        import cv2
        # Integrate fine highlights horizontally without bleeding across the bank.
        smooth = lambda x: cv2.GaussianBlur(x, (0, 0), max(0.52, h / 1800), sigmaY=0.42)
        filtered = smooth(out) * (hit / np.maximum(1e-4, smooth(hit)))[..., None]
        out += (filtered - out) * min(1.0, 2 * (1 - calm))
    return out, hit


@nb.njit(cache=True)
def _eddy(x, y, seed):
    i, j = int(np.floor(x)), int(np.floor(y))
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    low = _rand(i, j, seed) * (1 - u) + _rand(i + 1, j, seed) * u
    high = _rand(i, j + 1, seed) * (1 - u) + _rand(i + 1, j + 1, seed) * u
    return 2 * (low * (1 - v) + high * v) - 1


@nb.njit(cache=True)
def _puff(img, zbuf, sx, sy, sr, z, rgb, moment, density, seeds, radii, flip):
    h, w = zbuf.shape
    for i in range(len(sx)):
        r = sr[i]
        seed = int(seeds[i]) % 1000003
        for y in range(max(int(sy[i] - r), 0), min(int(sy[i] + r) + 1, h)):
            v = (sy[i] - y - 0.5) / r
            for x in range(max(int(sx[i] - r), 0), min(int(sx[i] + r) + 1, w)):
                u = (x + 0.5 - sx[i]) / r
                radius2 = u * u + v * v
                if radius2 >= 1 or zbuf[y, x] <= z[i] - radii[i]:
                    continue
                chord = np.sqrt(1 - radius2)
                # Fade into roofs and hills where they cut through a puff.
                visible = min(1.0, max(0.0, 0.5 + (zbuf[y, x] - z[i]) / (2 * radii[i] * chord)))
                # Warp smaller eddies by the larger ones. Their coordinates travel with the puff.
                a = _eddy(3.1 * u + 1.5, 3.8 * v * flip, seed)
                b = _eddy(6.7 * u + a, 9.3 * v * flip - 1.4 * a, seed + 1)
                fine = _eddy(16 * u - b, 21 * v * flip + 2 * a, seed + 2)
                fold = 0.63 * a + 0.32 * b + 0.19 * fine
                core = max(0., 1 - radius2 * (1.33 - 0.68 * fold))
                tau = density[i] * visible * core ** 2 * max(0.025, 0.76 + 1.15 * fold)
                alpha = 1 - np.exp(-tau)
                for c in range(3):
                    # First moment of irradiance gives each colour its own lit and self-shadowed side.
                    slope = u * moment[i, 0, c] + v * moment[i, 1, c] + 0.35 * chord * moment[i, 2, c]
                    source = max(0.0, rgb[i, c] + 1.48 * slope)
                    img[y, x, c] += alpha * (source - img[y, x, c])


def smoke_over(hdr: np.ndarray, z: np.ndarray, cam: Camera, puffs, lights, look: dict) -> None:
    """Back-to-front puffs. Density is optical depth, and the shading follows the lamps."""
    h, w = z.shape
    x, y, d = cam.project(puffs.pos, (w, h))
    ok = (d > np.maximum(puffs.r * 0.3, NEAR)) & (puffs.density > 1e-3) & (puffs.r > 0)
    lit = np.zeros((len(d), 3)) + np.array(look.get("ambient", (0.010, 0.012, 0.020)), float) * 1.4
    gradient = np.zeros((len(d), 3, 3))
    basis = np.stack((cam.right, cam.up, -cam.forward))
    gain = 0.045 * float(look.get("lightGain", 1.0)) * float(look.get("smokeGain", 0.12))
    for li in lights:
        delta = li.pos - puffs.pos
        e = (delta ** 2).sum(1) + li.size ** 2 + puffs.r ** 2 + 1e-12
        irradiance = np.asarray(li.rgb) * gain / e[:, None]
        lit += irradiance
        gradient += ((delta @ basis.T) / np.sqrt(e[:, None]))[:, :, None] * irradiance[:, None, :]
    order = np.flatnonzero(ok)[np.argsort(-d[ok])]
    r = puffs.r[order]
    _puff(hdr, z, x[order], y[order], np.minimum(1.25 * r * cam.focal(h) / d[order], 3 * h), d[order],
          lit[order], gradient[order], puffs.density[order], puffs.seed[order], r, np.sign(np.cross(cam.right, cam.forward) @ cam.up))
