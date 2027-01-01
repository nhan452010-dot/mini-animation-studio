"""Glowing streaks in linear light. The integral over a visible streak is I (f / d)^2."""
import numba as nb
import numpy as np

from film.camera import NEAR, Camera
from film.types import Segments

from .lens import blur_radius


@nb.njit(cache=True, inline="always")
def _weight(d2, falloff, sigma, radius, blend):
    # A resolved aperture replaces the Gaussian spot as the lens goes out of focus.
    g = max(0.0, np.exp(falloff * d2) - 0.00508607)  # zero at 3.25 sigma
    if blend <= 0:
        return g
    d = np.sqrt(d2)
    a = min(1.0, max(0.0, 0.5 + (radius - d) / (3.0 * sigma)))
    rim = 1 + 0.16 * min(1.0, d2 / (radius * radius)) ** 3
    return g * (1 - blend) + a * a * (3 - 2 * a) * rim * blend


@nb.njit(cache=True)
def _splat(img, zbuf, ax, ay, bx, by, z, sig, coc, rgb, needle):
    h, w = img.shape[:2]
    # Reuse a small scratch buffer for the many short, thin tails of a burst.
    weights = np.empty(512, np.float32)
    for i in range(len(ax)):
        s, r, beat = sig[i], coc[i], needle[i]
        dx, dy = bx[i] - ax[i], by[i] - ay[i]
        length2 = dx * dx + dy * dy
        mix = min(1., max(0., (r / s - 1.5) / 2.5))
        # During a long exposure the pupil sweeps along the track, softening its edges.
        if mix > 0:
            mix *= r * r / (r * r + length2)
        variance = s * s + 0.25 * r * r
        falloff = -0.5 / variance
        reach = r + 1.5 * s if mix >= 1 else 3.25 * np.sqrt(variance)
        left, right = min(ax[i], bx[i]) - reach, max(ax[i], bx[i]) + reach
        top, bottom = min(ay[i], by[i]) - reach, max(ay[i], by[i]) + reach
        if right < 0 or bottom < 0 or left >= w or top >= h:
            continue
        inv = 1.0 / max(length2, 1e-12)
        slope = dx / dy if abs(dy) > 1e-6 else 0.0
        half = reach * np.sqrt(1.0 + slope * slope)
        x0, x1 = int(np.ceil(left - .5)), int(np.floor(right - .5))
        y0, y1 = int(np.ceil(top - .5)), int(np.floor(bottom - .5))
        small = (x1 - x0 + 1) * (y1 - y0 + 1) <= len(weights)
        total = 0.0
        # Sum before clipping or testing depth. Hidden light must not reappear on visible pixels.
        for draw in range(2):
            k = 0
            for y in range(y0, y1 + 1):
                py = y + .5 - ay[i]
                lo, hi = x0, x1
                if not small and abs(dy) > 1e-6:
                    # Intersect this scanline with the strip around the segment.
                    centre = ax[i] + py * slope - .5
                    lo, hi = max(lo, int(np.ceil(centre - half))), min(hi, int(np.floor(centre + half)))
                for x in range(lo, hi + 1):
                    if small and draw:
                        f = weights[k]
                    else:
                        px = x + .5 - ax[i]
                        u = min(1., max(0., (px * dx + py * dy) * inv))
                        d2 = (px - u * dx) ** 2 + (py - u * dy) ** 2
                        if beat > 0:                                  # one spark flickers on its way, and its line is thin and dark at both ends
                            glow = (4 * u * (1 - u)) ** 0.7
                            d2 /= (0.55 + 0.45 * glow) ** 2
                            glow *= 1 + 0.22 * np.sin(6.2832 * (beat + u * (0.6 + 1.6 * beat)))
                            f = glow * _weight(d2, falloff, s, r, mix) if d2 < reach * reach else 0.0
                        else:
                            f = _weight(d2, falloff, s, r, mix) if d2 < reach * reach else 0.0
                        if small:
                            weights[k] = f
                    k += 1
                    if not draw:
                        total += f
                    elif f > 0 and 0 <= y < h and 0 <= x < w and zbuf[y, x] >= z[i]:
                        factor = f / max(total, 1e-12)
                        for c in range(3):
                            img[y, x, c] += rgb[i, c] * factor


def draw(hdr: np.ndarray, z: np.ndarray, cam: Camera, seg: Segments, gain: float = 1.0, soft: float | None = None, lens: tuple | None = None) -> None:
    """Adds the streaks to `hdr` in place. `z` hides what is behind the world, `soft` is the smallest blur in pixels (0.75, at full size 0.65),
    `lens` = film.lens_at(...) blurs what is out of focus."""
    if not len(seg.a):
        return
    h, w = hdr.shape[:2]
    if soft is None:
        soft = 0.75 if h <= 540 else 0.65
    a, b, f = cam.view(seg.a), cam.view(seg.b), cam.focal(h)
    near = NEAR * 1.5
    keep = (a[:, 2] > near) | (b[:, 2] > near)
    a, b, rgb, r = a[keep], b[keep], seg.rgb[keep], seg.r[keep]
    needle = np.zeros(len(a)) if seg.one is None else np.where(seg.one[keep] == 2, 1e-3 + np.modf(np.abs(rgb.sum(1)) * 7919.0)[0], 0)
    for p, q in ((a, b), (b, a)):                                    # cut streaks that pass the lens
        out = p[:, 2] <= near
        u = ((near - p[out, 2]) / (q[out, 2] - p[out, 2]))[:, None]
        p[out] = p[out] + (q[out] - p[out]) * u
    ax, ay, bx, by = w / 2 + f * a[:, 0] / a[:, 2], h / 2 - f * a[:, 1] / a[:, 2], w / 2 + f * b[:, 0] / b[:, 2], h / 2 - f * b[:, 1] / b[:, 2]
    dist = 0.5 * (a[:, 2] + b[:, 2])
    sig = np.maximum(r * f / dist * 0.5, max(soft, 0.65))
    coc = np.zeros_like(sig)
    if lens is not None:
        coc = np.minimum(blur_radius(dist, f, lens), 0.045 * h)
        rgb = rgb * np.clip((dist / lens[0] - 0.12) / 0.25, 0, 1)[:, None]      # nothing burns right in front of the glass
    big = 0.25 * h                                                   # something right at the lens: a wide glow, not a wall
    sig = np.minimum(sig, big)
    e = rgb * ((f / dist) ** 2)[:, None] * gain
    m = (np.abs(ax) < 4 * w) & (np.abs(bx) < 4 * w) & (np.abs(ay) < 4 * h) & (np.abs(by) < 4 * h) & (e.max(1) > 1e-7)
    _splat(hdr, z, ax[m].astype(np.float32), ay[m].astype(np.float32), bx[m].astype(np.float32), by[m].astype(np.float32),
           dist[m].astype(np.float32), sig[m].astype(np.float32), coc[m].astype(np.float32), e[m].astype(np.float32), needle[m].astype(np.float32))
