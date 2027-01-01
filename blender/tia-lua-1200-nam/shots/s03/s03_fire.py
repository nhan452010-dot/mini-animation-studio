"""Local fluid elements, depth-cut by the eaves and walls."""

from functools import lru_cache
import os
import sys

import numpy as np

from film import HERE
from kits.world.api import WORK


@lru_cache(maxsize=3)
def element(name):
    os.environ.setdefault("REALISTIC_WORK", str(WORK / "realkit"))
    path = str(HERE.parents[1] / "styles" / "realistic" / "blender")
    if path not in sys.path:
        sys.path.insert(0, path)
    from realkit import effects

    return effects.element(name)


def blaze(cam, view, s, t):
    window = element("window-fire")
    from realkit.volumes import Stage

    stage = Stage()
    a = t - s["t0"]
    b = t - s["pyro"][1]["t"]
    for i, (x, z, k) in enumerate([(-1.94, 1.25, 0.92), (1.94, 1.25, 0.84), (0, 0.48, 1.24)]):
        m = np.diag([k, 0.76, k, 1])
        m[:3, 3] = [x, -1.86, z]
        stage.add(window, 30 * a + 32 * i, m, dens=0.55, emis=0.78, fade=min(1, 0.12 + 2 * a))
    if b > 0:
        m = np.diag([-0.76, 0.79, 0.79, 1])
        m[:3, 3] = [0.08, 0, 1.51]
        stage.add(element("roof-fire"), 30 * b + 18, m, dens=1.52, emis=0.76, fade=min(1, b * 4))
    if b > 0.46:
        m = np.diag([-0.087, 0.083, 0.078, 1])
        m[0, 2] = -0.061
        m[:3, 3] = [-0.75, -0.75, 4.23]
        stage.add(element("smoke-column"), 30 * b + 42, m, dens=8, fade=min(1, (b - 0.46) * 1.35))
    h, w = view.z.shape
    optics = (cam.pos, [cam.right, cam.up, cam.forward], cam.focal(h), w / 2, h / 2)
    key = s["look"]["key"]
    fg = stage.render(optics, w, h, scale=0.8, sun_dir=key["dir"], sun_rgb=key["rgb"], sky_rgb=s["look"]["ambient"], zmax=view.z)
    # Fine eddies ride up through the larger features of the simulated flame.
    # Anchor noise to viewing direction so it follows the camera shake.
    import cv2
    from kits.world.sky import directions

    d = directions(cam, (w, h))
    u = (d[:, :, 0] * 14).astype(np.float32)
    v = ((d[:, :, 2] - a * 0.17) * 9).astype(np.float32)
    noise = np.random.default_rng(318).standard_normal((256, 256), dtype=np.float32)
    field = np.zeros_like(u)
    for k in (1, 2, 4, 8, 16, 32):
        field += cv2.remap(noise, k * (u + 0.36 * v), k * v, cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP) / k**0.53
    heat = np.clip(fg[:, :, 1] * 0.62, 0.01, 1.4)
    pulse = np.exp(0.49 * field) * heat**0.72
    fg[:, :, :3] *= (0.21 + 0.79 * pulse[:, :, None]) * np.array([1, 0.79, 0.61], np.float32)
    view.hdr = view.hdr * (1 - fg[:, :, 3:]) + fg[:, :, :3]
    view.sky = view.sky * (1 - fg[:, :, 3])


def mountains(cam, view, s, t):
    """Cloud streaks and successive granite ridges in angular coordinates."""
    import cv2
    from kits.world.sky import directions

    h, w = view.z.shape
    d = directions(cam, (w, h))
    x = np.arctan2(d[:, :, 0], d[:, :, 1]).astype(np.float32)
    y = np.arcsin(d[:, :, 2]).astype(np.float32)
    rng = np.random.default_rng(303)
    noise = rng.standard_normal((384, 640), dtype=np.float32)
    vapour = np.zeros_like(x)
    for k in [1, 2, 4, 8, 16, 32]:
        vapour += cv2.remap(noise, (x - 0.006 * (t - s["t0"])) * (k * 6), (y - 0.12 * x) * k * 28, cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP) / k**0.66
    cloud = np.clip(0.29 + vapour * 0.23, 0, 0.83) * view.sky
    view.hdr += cloud[:, :, None] * np.array([0.009, 0.014, 0.027], np.float32)
    view.sky -= cloud
    for layer in range(3):
        ridge = 0.265 - 0.078 * layer + 0.079 * np.sin(8 * x + layer * 5) + 0.031 * np.cos(21 * x - layer)
        for octave in range(6):
            ridge += 0.018 * np.sin(46 * 2**octave * x + rng.uniform(0, 6.28)) / 1.7**octave
        mask = y < ridge
        rgb = np.array([0.007, 0.012, 0.022], np.float32) * 0.46**layer
        view.hdr[mask] = view.hdr[mask] + view.sky[mask, None] * rgb
        view.sky[mask] = 0
