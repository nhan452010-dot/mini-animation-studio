"""Thin lens in metres. Defocus the scene before adding the stars."""
import cv2
import numpy as np

from film.camera import Camera


def blur_radius(z, focal: float, lens: tuple[float, float]):
    """Radius in pixels of the blur circle of things at depth z (metres); focal = focal length in pixels."""
    focus, width = lens
    z = np.maximum(np.where(np.isfinite(z), z, 1e9), 1e-4)
    return 0.5 * width * np.abs(z - focus) / (z * focus) * focal


def _disc(img, radius):
    # Integrate across the last pixel of the pupil. A mild rim keeps point lights round.
    n = int(np.ceil(radius))
    y, x = np.ogrid[-n:n+1, -n:n+1]
    d = np.hypot(x, y)
    k = np.clip(radius + .5 - d, 0, 1) * (1 + .16 * np.minimum(d / radius, 1) ** 6)
    return cv2.filter2D(img, -1, (k / k.sum()).astype(np.float32), borderType=cv2.BORDER_REFLECT)


def defocus(hdr: np.ndarray, z: np.ndarray, cam: Camera, lens: tuple[float, float]) -> np.ndarray:
    """Scatter each depth into neighbouring aperture sizes, including its coverage.

    An in-focus pixel neither sends light into the background nor collects any from it.
    Normalising by the visible part of the disc avoids a dark fringe along that outline.
    """
    h, w = z.shape
    r = np.minimum(blur_radius(z, cam.focal(h), lens), .045 * h).astype(np.float32)
    largest = float(r.max())
    if largest <= .5:
        return hdr
    if r.min() == largest:
        return np.maximum(_disc(hdr, largest), 0)

    # Only the fraction out of focus travels through the aperture.
    soft = np.clip((r - .5) / .75, 0, 1)
    total = np.zeros((h, w, 4), np.float32)
    radii = [1.25]
    while radii[-1] < largest:
        radii.append(min(radii[-1] * 1.55, largest))
    remaining = soft
    for i, radius in enumerate(radii):
        above = np.clip((r - radius) / (radii[i+1] - radius), 0, 1) if i+1 < len(radii) else 0.
        weight, remaining = remaining - above, above
        if not weight.any():
            continue
        layer = np.empty_like(total)
        layer[..., :3] = hdr * weight[..., None]
        layer[..., 3] = weight
        # Wide discs need fewer samples. Keep the reduction integral so a point keeps its energy.
        scale = 4 if radius >= 48 else 2 if radius >= 24 else 1
        if scale > 1 and not (h % scale or w % scale):
            small = cv2.resize(layer, (w // scale, h // scale), interpolation=cv2.INTER_AREA)
            total += cv2.resize(_disc(small, radius / scale), (w, h))
        else:
            total += _disc(layer, radius)
    blurred = np.maximum(total[..., :3], 0) / np.maximum(total[..., 3:], 1e-6)
    # At a depth boundary the visible fraction varies across the aperture.
    # Balance only the defocused light. Never scale the sharp foreground.
    spread = blurred * soft[..., None]
    source = hdr * soft[..., None]
    energy = lambda img: np.array(cv2.sumElems(img)[:3])
    balance = energy(source) / np.maximum(energy(spread), 1e-20)
    return hdr - source + spread * balance.astype(hdr.dtype)
