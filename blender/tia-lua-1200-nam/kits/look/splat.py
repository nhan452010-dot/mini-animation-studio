"""Glowing streaks into a linear HDR picture. Energy is kept: a star that is smaller than a pixel spreads its light, it never flickers."""
import numba as nb
import numpy as np

from film.camera import NEAR, Camera
from film.types import Segments

from .lens import blur_radius


@nb.njit(cache=True, fastmath=True)
def _splat(img, zbuf, ax, ay, bx, by, z, sig, rgb):
    h, w = img.shape[:2]
    for i in range(len(ax)):
        s = sig[i]
        reach = 3.0 * s
        x0, x1 = min(ax[i], bx[i]) - reach, max(ax[i], bx[i]) + reach
        y0, y1 = min(ay[i], by[i]) - reach, max(ay[i], by[i]) + reach
        if x1 < 0 or y1 < 0 or x0 >= w or y0 >= h:
            continue
        dx, dy = bx[i] - ax[i], by[i] - ay[i]
        l2 = dx * dx + dy * dy
        length = np.sqrt(l2)
        norm = 1.0 / (length * s * 2.5066 + 6.2832 * s * s)
        k = -0.5 / (s * s)
        r, g, b = rgb[i, 0] * norm, rgb[i, 1] * norm, rgb[i, 2] * norm
        for y in range(max(int(y0), 0), min(int(y1) + 1, h)):
            py = y + 0.5 - ay[i]
            # part of this row within reach of the streak
            for x in range(max(int(x0), 0), min(int(x1) + 1, w)):
                if zbuf[y, x] < z[i]:
                    continue
                px = x + 0.5 - ax[i]
                u = 0.0 if l2 < 1e-9 else min(1.0, max(0.0, (px * dx + py * dy) / l2))
                ex, ey = px - u * dx, py - u * dy
                e = k * (ex * ex + ey * ey)
                if e > -4.5:
                    f = np.exp(e) - 0.0111                          # reaches zero at the rim, so that no edge shows
                    img[y, x, 0] += r * f
                    img[y, x, 1] += g * f
                    img[y, x, 2] += b * f


def draw(hdr: np.ndarray, z: np.ndarray, cam: Camera, seg: Segments, gain: float = 1.0, soft: float = 0.75, lens: tuple | None = None) -> None:
    """Adds the streaks to `hdr` in place. `z` hides what is behind the world, `soft` is the smallest blur in pixels,
    `lens` = film.lens_at(...) blurs what is out of focus."""
    if not len(seg.a):
        return
    h, w = hdr.shape[:2]
    a, b, f = cam.view(seg.a), cam.view(seg.b), cam.focal(h)
    near = NEAR * 1.5
    keep = (a[:, 2] > near) | (b[:, 2] > near)
    a, b, rgb, r = a[keep], b[keep], seg.rgb[keep], seg.r[keep]
    for p, q in ((a, b), (b, a)):                                    # cut streaks that pass the lens
        out = p[:, 2] <= near
        u = ((near - p[out, 2]) / (q[out, 2] - p[out, 2]))[:, None]
        p[out] = p[out] + (q[out] - p[out]) * u
    ax, ay, bx, by = w / 2 + f * a[:, 0] / a[:, 2], h / 2 - f * a[:, 1] / a[:, 2], w / 2 + f * b[:, 0] / b[:, 2], h / 2 - f * b[:, 1] / b[:, 2]
    dist = 0.5 * (a[:, 2] + b[:, 2])
    sig = np.maximum(r * f / dist * 0.5, soft)
    if lens is not None:
        sig = np.hypot(sig, 0.5 * blur_radius(dist, f, lens))
        rgb = rgb * np.clip((dist / lens[0] - 0.12) / 0.25, 0, 1)[:, None]      # nothing burns right in front of the glass
    big = 0.25 * w                                                   # something right at the lens: a wide glow, not a wall
    sig = np.minimum(sig, big)
    e = rgb * ((f / dist) ** 2)[:, None] * gain
    m = (np.abs(ax) < 4 * w) & (np.abs(bx) < 4 * w) & (np.abs(ay) < 4 * h) & (np.abs(by) < 4 * h) & (e.max(1) > 1e-7)
    _splat(hdr, z, ax[m].astype(np.float32), ay[m].astype(np.float32), bx[m].astype(np.float32), by[m].astype(np.float32),
           dist[m].astype(np.float32), sig[m].astype(np.float32), e[m].astype(np.float32))
