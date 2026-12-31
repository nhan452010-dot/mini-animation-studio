"""Sky for the world kit: colours of the night, stars, moon, the glow of haze around a burst, and the camera that a still water surface looks through."""
import numba as nb
import numpy as np

from film.camera import Camera


def directions(cam: Camera, size) -> np.ndarray:
    """View direction of every pixel, (h, w, 3), unit length."""
    w, h = size
    return _rays(cam.forward, cam.right, cam.up, cam.focal(h), w, h)


@nb.njit(cache=True)
def _rays(forward, right, up, f, w, h):
    """Orthonormal camera axes let us normalise without full-frame temporaries."""
    d = np.empty((h, w, 3))
    for y in range(h):
        v = (h / 2 - y - 0.5) / f
        for x in range(w):
            u = (x + 0.5 - w / 2) / f
            inv = 1.0 / np.sqrt(1 + u * u + v * v)
            for c in range(3):
                d[y, x, c] = (forward[c] + right[c] * u + up[c] * v) * inv
    return d


def mirror(cam: Camera) -> Camera:
    """The camera under the water that sees what the surface z = 0 reflects: pixel for pixel, so its picture is upside down on purpose."""
    s = np.array([1.0, 1.0, -1.0])
    return Camera(cam.pos * s, cam.right * s, cam.up * s, cam.forward * s, cam.vfov)


@nb.njit(cache=True, parallel=False)
def _halo(out, d, pos, lp, lc, reach):
    h, w = d.shape[:2]
    for y in range(h):
        for x in range(w):
            for j in range(len(lp)):
                qx, qy, qz = lp[j, 0] - pos[0], lp[j, 1] - pos[1], lp[j, 2] - pos[2]
                along = qx * d[y, x, 0] + qy * d[y, x, 1] + qz * d[y, x, 2]
                b = np.sqrt(max(qx * qx + qy * qy + qz * qz - along * along, 0.0) + lc[j, 3] ** 2)
                # A slight forward lobe keeps the central haze bright without tinting the entire sky.
                cosine = along / np.sqrt(along * along + b * b)
                phase = 0.085 + 0.86 * max(0.0, cosine) ** 33
                k = (np.pi / 2 + np.arctan(along / b)) / b * np.exp(-max(along, 0.0) / reach) * phase / (4 * np.pi * reach)
                for c in range(3):
                    out[y, x, c] += lc[j, c] * k


def halo(cam: Camera, size, lights, reach: float) -> np.ndarray:
    """Light of the bursts that haze scatters into the lens (once, no shadows). reach: metres after which haze hides 63 %."""
    import cv2
    w, h = size
    small = (max(w // 6, 1), max(h // 6, 1))
    out = np.zeros((small[1], small[0], 3))
    if len(lights):
        _halo(out, directions(cam, small), cam.pos, np.array([li.pos for li in lights], float), np.array([[*li.rgb, max(li.size, 1e-3)] for li in lights], float), float(reach))
    return cv2.resize(out.astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC).clip(0)
