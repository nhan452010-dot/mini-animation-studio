"""Finite-depth camera moves between two or three plate positions."""
import numba as nb
import numpy as np

from film.camera import NEAR

from . import api


def _basis(cam, w, h):
    """Camera ray through the integer pixel centre (x, y), with forward component one."""
    dx, dy = cam.right / cam.focal(h), -cam.up / cam.focal(h)
    return np.column_stack((dx, dy, cam.forward - dx * ((w - 1) / 2) - dy * ((h - 1) / 2)))


@nb.njit(cache=True)
def _project(transform, offset, hdr, z, sky, wet, weight, sums, nearest):
    """Splat a bilinear footprint. Keep only the front surface even if it came from the farther camera."""
    h, w = nearest.shape
    for y in range(z.shape[0]):
        for x in range(z.shape[1]):
            d = z[y, x]
            inv = 0.0 if np.isinf(d) else 1.0 / max(NEAR, d)
            q = transform[2, 0] * x + transform[2, 1] * y + transform[2, 2] + offset[2] * inv
            if q <= 0 or d * q <= NEAR:
                continue
            depth = d * q
            u = (transform[0, 0] * x + transform[0, 1] * y + transform[0, 2] + offset[0] * inv) / q
            v = (transform[1, 0] * x + transform[1, 1] * y + transform[1, 2] + offset[1] * inv) / q
            if not (-1 < u < w and -1 < v < h):
                continue
            i, j = int(np.floor(u)), int(np.floor(v))
            for b in range(max(0, j), min(h, j + 2)):
                for a in range(max(0, i), min(w, i + 2)):
                    k = (1 - abs(u - a)) * (1 - abs(v - b)) * weight
                    if k <= 1e-8 * weight or depth > 1.015 * nearest[b, a]:
                        continue
                    if depth * 1.015 < nearest[b, a]:
                        sums[b, a, :] = 0
                    nearest[b, a] = min(nearest[b, a], depth)
                    for c in range(3):
                        sums[b, a, c] += k * hdr[y, x, c]
                    sums[b, a, 3] += k * sky[y, x]
                    sums[b, a, 4] += k * wet[y, x]
                    sums[b, a, 5] += k


def slide(plates_a, plates_b, lights, cam, look, own=1.0, *, plates_c=None):
    """Like relit, but the camera can move. Bracket the move with two views of the same size.
    Add plates_c=... for a third line of sight into occlusions. Unseen pixels are open sky."""
    plates = [plates_a, plates_b] if plates_c is None else [plates_a, plates_b, plates_c]
    h, w = plates_a.z.shape
    if any(p.z.shape != (h, w) for p in plates):
        raise ValueError("slide needs matching plate sizes")
    distance = np.array([np.linalg.norm(p.cam.pos - cam.pos) for p in plates])
    if distance.min() < 1e-9:
        return api.relit(plates[distance.argmin()], lights, cam, look, own)
    nearest = np.full((h, w), np.inf, np.float32)
    sums = np.zeros((h, w, 6), np.float32)
    target = np.linalg.inv(_basis(cam, w, h))
    for p, weight in zip(plates, distance.min() / distance):
        # A turn or slight zoom out can expose both sides. Project the real margin into the original crop.
        source = p.border or p
        view = api.relit(source, lights, source.cam, look, own)
        basis = _basis(source.cam, view.z.shape[1], view.z.shape[0])
        _project(target @ basis, target @ (source.cam.pos - cam.pos), view.hdr, view.z, view.sky, view.wet, weight, sums, nearest)
    empty = sums[..., 5] == 0
    sums[empty, 3] = 1
    sums[empty, 5] = 1
    sums[..., :5] /= sums[..., 5:]
    return api.View(sums[..., :3].copy(), nearest, sums[..., 3].copy(), sums[..., 4].copy())
