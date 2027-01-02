"""The same wooded bank and banks of cold air in both views of the river."""

from functools import lru_cache

import cv2
import numpy as np


@lru_cache(1)
def weather():
    rng = np.random.default_rng(818)
    # A long strip of folded hills, eroded down to the scale of tree crowns.
    hills = []
    for _ in range(3):
        hill = sum(cv2.resize(rng.normal(size=(1, 9 * 2**k)), (16384, 1), interpolation=cv2.INTER_CUBIC) * 0.59**k for k in range(11))
        hills.append(hill.ravel())
    fog = sum(cv2.resize(rng.normal(size=(8 * 2**k, 8 * 2**k)), (1024, 1024), interpolation=cv2.INTER_CUBIC) * 0.68**k for k in range(8))
    return hills, fog.astype(np.float32)


def vapour(x, y):
    return cv2.remap(weather()[1], x.astype("f"), y.astype("f"), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def banks(hdr, z, eye, t, colour):
    h, w = z.shape
    # The horizon depends on azimuth. The mist in front crosses the line of sight much faster.
    x = (np.arange(w, dtype="f") + 0.5 - w / 2) / eye.focal(h)
    y = (h / 2 - np.arange(h, dtype="f")[:, None] - 0.5) / eye.focal(h)
    along = eye.forward[1] + y * eye.up[1] + x * eye.right[1]
    across = (eye.forward[0] + y * eye.up[0] + x * eye.right[0]) / along
    slope = (eye.forward[2] + y * eye.up[2]) / along
    u = ((np.arctan(across) + 1.57) * 5200).astype(int).clip(0, 16383)
    free = z > 12
    for hill, height, dist, tint in zip(weather()[0], (0.10, 0.06, 0.018), (680, 290, 110), (0.72, 0.43, 0.20)):
        ridge = height * (1 + 0.32 * hill[u]) - eye.pos[2] / dist
        a = np.clip((ridge - slope) * eye.focal(h) + 0.5, 0, 1) * free
        hdr += ((np.array([0.009, 0.016, 0.032]) * tint - hdr) * a[..., None]).astype("f")
    # Stratified puffs. Advect each layer with its own wind, folded at the top by shear.
    mist = np.zeros_like(across)
    for d, speed in ((54, 0.28), (21, 0.12), (11, 0.19)):
        a = (eye.pos[0] + across * d - speed * t) * 22
        b = (slope * d + eye.pos[2]) * 53
        q = vapour(a, b)
        mist += np.maximum(0.1, 1.3 + 0.52 * vapour(a + 280 + q * 13, b + q * 23)) * np.exp(-(((b - 31 - q * 8) / (d * 2.4)) ** 2))
    hdr += (mist * free)[..., None] * colour


def pool(frame, cam, t, lamp):
    """Single scattering in a shallow layer of suspended silt and the first centimetres of cold air."""
    h, w = frame.z.shape
    f = cam.focal(h)
    p = lamp.pos
    x = (np.arange(w, dtype="f") + 0.5 - w / 2) / f
    y = (h / 2 - np.arange(h, dtype="f")[:, None] - 0.5) / f
    d = cam.pos[2] / np.maximum(0.00001, -cam.forward[2] - y * cam.up[2])
    dx = cam.pos[0] + d * (cam.forward[0] + x * cam.right[0] + y * cam.up[0]) - p[0]
    dy = cam.pos[1] + d * (cam.forward[1] + x * cam.right[1] + y * cam.up[1]) - p[1]
    # Fine circular ridges centred below the hovering coal catch grazing rays.
    dist = np.hypot(dx, dy)
    ripple = np.sin(335 * dist + 1.2 * np.sin(240 * dx + 60 * dy) * np.sin(81 * dy - 4 * t) - 10 * t + 0.7 * np.sin(132 * dy + 3 * t)) * np.exp(
        -dist * 11
    )
    scatter = (1 + 0.42 * ripple) * p[2] / (dist**2 + p[2] ** 2) ** 1.5
    frame.hdr += ((frame.z >= d * 0.999) * scatter)[..., None] * lamp.rgb * 0.006

    # A cross-section through the lamp's plane. The diffusion length shrinks as the coal stops.
    u, v, depth = cam.project(p, (w, h))
    a = ((np.arange(w, dtype="f") - u) * depth / f)[None, :]
    b = ((v - np.arange(h, dtype="f")) * depth / f)[:, None]
    density = vapour(650 * a - t * 24 + 0 * b, 1550 * b + 0 * a)
    mist = np.maximum(0.1, 1 + 0.40 * density) * np.exp(-abs(b + 0.4 * p[2]) * 23) / np.sqrt(0.00015 + a * a + b * b)
    frame.hdr += (mist * np.clip((frame.z / depth - 0.74) * 4, 0, 1))[..., None] * lamp.rgb**0.65 * 0.0035
