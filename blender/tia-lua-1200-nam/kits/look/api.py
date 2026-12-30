"""Look kit. Version 0 is a reference; lane C replaces the inside. The three functions keep their names, arguments and meaning.

    sparks(hdr, z, cam, seg, gain, soft, lens)   adds glowing streaks to a linear picture, hidden by what is in front of them
    defocus(hdr, z, cam, lens)                   blur by depth; lens = film.lens_at(shot, t)
    develop(hdr, shot, t)                        linear light -> finished 8 bit sRGB picture: exposure, bloom, film curve, grade
"""
import cv2
import numpy as np

from .lens import defocus
from .splat import draw as sparks

__all__ = ["bloom", "defocus", "develop", "sparks"]


def bloom(hdr: np.ndarray, strength: float) -> np.ndarray:
    """Light that spills in the lens: a sum of wide blurs, as wide in a preview as in the final picture. Energy is kept, so `strength` is the part that leaves its place."""
    h, w = hdr.shape[:2]
    weights, steps, small = (0.34, 0.26, 0.18, 0.13, 0.09), [], hdr
    for k in range(1, 6):
        wide = min(w, max(540 >> k, 1))
        small = cv2.resize(small, (wide, max(round(h * wide / w), 1)), interpolation=cv2.INTER_AREA)
        steps.append(small)
    glow = None
    for x, weight in zip(reversed(steps), reversed(weights)):          # from the coarsest blur to the finest, so that no grid shows
        glow = x * weight if glow is None else x * weight + cv2.resize(glow, (x.shape[1], x.shape[0]), interpolation=cv2.INTER_LINEAR)
        glow = cv2.GaussianBlur(glow, (0, 0), 1.5)
    return hdr * (1 - strength) + cv2.resize(glow, (w, h), interpolation=cv2.INTER_LINEAR) * strength


def develop(hdr: np.ndarray, shot: dict, t: float) -> np.ndarray:
    """The curve works on the brightest channel, so a red star stays red; only far above white does it bleach to a hot core."""
    if any(a <= t < b for a, b in shot.get("black", [])):             # written darkness: [[from, to]]
        return np.zeros(hdr.shape, np.uint8)
    look = shot.get("look", {})
    x = np.nan_to_num(np.maximum(hdr, 0), posinf=1e4).astype(np.float32)
    x = np.minimum(x, 400.0) * float(look.get("exposure", 1.0))
    x = bloom(x, float(look.get("bloom", 0.16)))
    m = x.max(-1, keepdims=True) + 1e-9
    y = 1 - np.exp(-1.15 * m)                                         # brightness after the curve
    out = x / m * y
    white = np.clip((np.log2(m) - 1.6) / 4.6, 0, 1) ** 1.4            # 3 stops over white starts to bleach
    out = out + (y - out) * white
    for w in shot.get("white", []):                                   # flashes that the cut needs: [{"t": .., "seconds": .., "amount": ..}]
        u = 1 - abs(t - w["t"]) / w["seconds"]
        if u > 0:
            out = out + (1 - out) * w.get("amount", 1.0) * u * u * (3 - 2 * u)
    out = np.where(out <= 0.0031308, 12.92 * out, 1.055 * np.maximum(out, 1e-9) ** (1 / 2.4) - 0.055)
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)
