"""What a moving camera does during the open shutter: sparks near the lens become long streaks, the land smears along the flight.

    streaks = sweep(segments, cam, before, after, size)      the same light, drawn out by the way from camera `before` (shutter opens) to `after` (shutter closes)
    picture = smear(hdr, z, cam, before, after)              land, sky and smoke, blurred along the path of every pixel

`cam` is the camera in the middle, the one that draws. All three have the same angle of view. Give a sweep() to sparks() like any other segments."""
import numba as nb
import numpy as np

from film.camera import Camera
from film.types import Segments

CLOSEST = 0.35          # metres: a spark nearer than this has passed the lens
WIDEST = 1.6            # streaks are cut where they leave the picture by this much (1 = the edge)


@nb.njit(cache=True)
def _cut(p, q, kx, ky):
    """The part [lo, hi] of the way from p to q that lies in front of the lens and near the picture. Planes through the lens keep this exact in space."""
    n = len(p)
    lo, hi = np.zeros(n), np.ones(n)
    for i in range(n):
        for k in range(5):
            if k == 0:
                a, b = p[i, 2] - CLOSEST, q[i, 2] - CLOSEST
            elif k < 3:
                s = 1 if k == 1 else -1
                a, b = kx * p[i, 2] + s * p[i, 0], kx * q[i, 2] + s * q[i, 0]
            else:
                s = 1 if k == 3 else -1
                a, b = ky * p[i, 2] + s * p[i, 1], ky * q[i, 2] + s * q[i, 1]
            if a < 0 and b < 0:
                hi[i] = -1
                break
            if a < 0:
                lo[i] = max(lo[i], a / (a - b))
            elif b < 0:
                hi[i] = min(hi[i], a / (a - b))
    return lo, hi


def sweep(seg: Segments, cam: Camera, before: Camera, after: Camera, size, most: int = 64) -> Segments:
    if not len(seg.a):
        return seg
    w, h = size
    f = cam.focal(h)
    a0, a1, b0, b1 = before.view(seg.a), after.view(seg.a), before.view(seg.b), after.view(seg.b)
    seen = np.maximum(np.maximum(a0[:, 2], a1[:, 2]), np.maximum(b0[:, 2], b1[:, 2])) > CLOSEST
    one = np.zeros(len(seen), bool) if seg.one is None else seg.one > 0
    a0, a1, b0, b1, rgb, r, one = (x[seen] for x in (a0, a1, b0, b1, seg.rgb, seg.r, one))
    a0[one], b1[one] = b0[one], a1[one]                                               # a single spark draws one line: from where it was at the start to where it is at the end
    depth = np.maximum(0.25 * (a0[:, 2] + a1[:, 2] + b0[:, 2] + b1[:, 2]), CLOSEST)
    flat = lambda p: p[:, :2] / np.maximum(p[:, 2:], 0.5 * depth[:, None])
    long = lambda p, q: f * np.linalg.norm(flat(p) - flat(q), axis=1)
    moved, own = np.maximum(long(a0, a1), long(b0, b1)), np.maximum(long(a0, b0), long(a1, b1))
    wide = 2.2 * np.maximum(0.5 * r * f / depth, 0.75)
    n = np.clip(np.ceil(np.minimum(moved, own) / wide), 1, most).astype(int)          # strokes side by side that fill the area it sweeps
    i = np.repeat(np.arange(len(n)), n)
    u = (np.arange(len(i)) - np.repeat(np.cumsum(n) - n, n) + 0.5) / n[i]
    along = (moved >= own)[i, None]                                                   # strokes along the flight, or copies of the streak at several moments
    u = u[:, None]
    p = np.where(along, a0[i] + (b0[i] - a0[i]) * u, a0[i] + (a1[i] - a0[i]) * u)
    q = np.where(along, a1[i] + (b1[i] - a1[i]) * u, b0[i] + (b1[i] - b0[i]) * u)
    k = WIDEST / (2 * f)
    lo, hi = _cut(p, q, k * w, k * h)
    ok = hi > lo
    p, q, lo, hi, i = p[ok], q[ok], lo[ok, None], hi[ok, None], i[ok]
    p, q = p + (q - p) * lo, p + (q - p) * hi
    mean = 0.5 * (p[:, 2] + q[:, 2])
    share = (hi - lo)[:, 0] / n[i] * mean ** 2 / np.maximum(p[:, 2] * q[:, 2], 1e-9)   # the light that arrives grows as the spark comes nearer: integral of 1 / z^2
    axes = np.stack([cam.right, cam.up, cam.forward])
    needle = one[i] & (moved[i] * (hi - lo)[:, 0] > 5)
    return Segments(cam.pos + p @ axes, cam.pos + q @ axes, rgb[i] * share[:, None], r[i], np.where(needle, 2, 0).astype(np.uint8))


@nb.njit(cache=True, parallel=True, fastmath=True)
def _smear(img, z, m0, d0, m1, d1, most):
    """m, d: pixel (x, y, 1) at depth z -> the other camera's picture, m (x, y, 1) + d / z."""
    h, w = z.shape
    out = np.empty_like(img)
    for y in nb.prange(h):
        for x in range(w):
            inv = 1.0 / z[y, x] if z[y, x] < 1e8 else 0.0
            ends = (0.0, 0.0, 0.0, 0.0)
            q0 = m0[2, 0] * x + m0[2, 1] * y + m0[2, 2] + d0[2] * inv
            q1 = m1[2, 0] * x + m1[2, 1] * y + m1[2, 2] + d1[2] * inv
            ends = ((m0[0, 0] * x + m0[0, 1] * y + m0[0, 2] + d0[0] * inv) / max(q0, 0.2) - x, (m0[1, 0] * x + m0[1, 1] * y + m0[1, 2] + d0[1] * inv) / max(q0, 0.2) - y,
                    (m1[0, 0] * x + m1[0, 1] * y + m1[0, 2] + d1[0] * inv) / max(q1, 0.2) - x, (m1[1, 0] * x + m1[1, 1] * y + m1[1, 2] + d1[1] * inv) / max(q1, 0.2) - y)
            length = np.sqrt((ends[2] - ends[0]) ** 2 + (ends[3] - ends[1]) ** 2)
            n = min(most, int(length * 0.75) + 1)
            if n < 2:
                out[y, x] = img[y, x]
                continue
            cut = min(1.0, 0.22 * h / length)                                          # a blur longer than this only costs time
            r = g = b = total = 0.0
            for k in range(n):
                u = (k + 0.5) / n * 2 - 1
                open_ = 1 - u * u                                                      # a shutter opens and closes: a smeared lamp ends softly, not like a cut bar
                total += open_
                e = 0 if u < 0 else 2
                gx, gy = x + abs(u) * ends[e] * cut, y + abs(u) * ends[e + 1] * cut
                gx, gy = min(max(gx, 0.0), w - 1.001), min(max(gy, 0.0), h - 1.001)
                i, j = int(gx), int(gy)
                p, s = gx - i, gy - j
                for (a, c, v) in ((j, i, open_ * (1 - p) * (1 - s)), (j, i + 1, open_ * p * (1 - s)), (j + 1, i, open_ * (1 - p) * s), (j + 1, i + 1, open_ * p * s)):
                    r += img[a, c, 0] * v
                    g += img[a, c, 1] * v
                    b += img[a, c, 2] * v
            out[y, x, 0], out[y, x, 1], out[y, x, 2] = r / total, g / total, b / total
    return out


def smear(hdr: np.ndarray, z: np.ndarray, cam: Camera, before: Camera, after: Camera, most: int | None = None) -> np.ndarray:
    h, w = z.shape
    most = most or round(0.18 * h)                                                     # fewer steps than pixels would leave a pattern of copies

    def rays(c):
        dx, dy = c.right / c.focal(h), -c.up / c.focal(h)
        return np.column_stack((dx, dy, c.forward - dx * ((w - 1) / 2) - dy * ((h - 1) / 2)))

    go = []
    for c in (before, after):
        back = np.linalg.inv(rays(c))
        go += [back @ rays(cam), back @ (cam.pos - c.pos)]
    return _smear(hdr.astype(np.float32), z.astype(np.float32), *go, most)
