"""Depth of field of a thin lens. `lens` is (focus distance, width of the aperture) in metres, as film.lens_at gives it."""
import cv2
import numpy as np

from film.camera import Camera


def blur_radius(z, focal: float, lens: tuple[float, float]):
    """Radius in pixels of the blur circle of things at depth z (metres); focal = focal length in pixels."""
    focus, width = lens
    z = np.maximum(np.where(np.isfinite(z), z, 1e9), 1e-4)
    return 0.5 * width * np.abs(z - focus) / (z * focus) * focal


def defocus(hdr: np.ndarray, z: np.ndarray, cam: Camera, lens: tuple[float, float]) -> np.ndarray:
    """A quick blur by depth: good for the storyboard and for soft backgrounds, not for soft edges in front of sharp things."""
    h = hdr.shape[0]
    r = np.minimum(blur_radius(z, cam.focal(h), lens), 0.045 * h).astype(np.float32)
    if r.max() < 0.6:
        return hdr
    r = np.minimum(r, cv2.GaussianBlur(r, (0, 0), max(0.004 * h, 0.8)))          # what is in focus keeps its edge
    levels = [q * h / 960 for q in (0.0, 1.2, 2.6, 5.5, 11.0, 22.0, 44.0)]
    out, below = np.zeros_like(hdr), hdr
    for k in range(1, len(levels)):
        lo, hi = levels[k - 1], levels[k]
        soft = np.clip((r - 0.5 * lo) / (0.25 * hi), 0.0002, 1).astype(np.float32)[..., None]        # sharp things do not glow into the blur behind them
        above = cv2.GaussianBlur(hdr * soft, (0, 0), hi * 0.75) / cv2.GaussianBlur(soft, (0, 0), hi * 0.75)[..., None]
        m = (r >= lo) & ((r < hi) if k < len(levels) - 1 else True)
        u = np.clip((r - lo) / (hi - lo), 0, 1)[..., None]
        out[m] = (below * (1 - u) + above * u)[m]
        below = above
    return out
